"""Application-level PDF analysis, page lineage and bounded processing.

Extracted from the MCP transport in Phase C1.5. The existing three-phase PDF
pipeline is preserved: deterministic preparation, selective VLM routing, then
sequential per-page perception through the canonical orchestration callable.

Transport adapters resolve allowed paths and serialize results. This service
owns PDF validation, resource limits, temporary resources, page evidence and
Phase B/C1.4 provenance. It never imports MCP classes and never invokes a VLM
directly: page perception is injected from ``reason_perception()``.
"""

from __future__ import annotations

import dataclasses
import math
import os
import tempfile
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from uvie.application.provenance_capture import (
    asset_source_hash,
    build_provenance,
    evidence_to_dict,
    normalize_parent_ids,
    provenance_to_dict,
    source_evidence,
)
from uvie.application.resource_gate import check_ram_available
from uvie.domain.enums import CoordinateSpace
from uvie.domain.errors import MEDIA_LIMIT_EXCEEDED, PDF_PARSE_FAILED, RESOURCE_LIMIT
from uvie.domain.models import Evidence, MediaAsset
from uvie.domain.perception import EvidenceValidator
from uvie.media.pdf_ingestor import PdfIngestor, PdfRasterLimitError

VLM_COMPLEXITY_THRESHOLD = 0.45
VLM_MAX_PAGE_FRACTION = 0.25
DEFAULT_MAX_FILE_BYTES = 500 * 1024 * 1024
DEFAULT_MAX_RASTER_PIXELS = 40_000_000
_PDF_IDENTITY_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://uvie.local/evidence/pdf")


class PagePerception(Protocol):
    """Canonical per-page perception boundary (``reason_perception``)."""

    def __call__(
        self,
        asset: MediaAsset,
        question: str | None,
        options: dict[str, Any] | None = None,
        *,
        run_ocr: bool = True,
        vlm_policy: str = "always",
        max_tiles: int = 8,
        vlm_reason: str | None = None,
        tiles: bool = False,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], Any]: ...


class PdfAnalysisError(RuntimeError):
    """Safe application failure mapped by transports to the existing taxonomy."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(message)


@dataclasses.dataclass(frozen=True)
class PdfAnalysisOptions:
    question: str | None = None
    page_range: str | None = None
    max_pages: int = 20
    raster_dpi: int = 150
    max_vlm_pages: int | None = None
    vlm_threshold: float = VLM_COMPLEXITY_THRESHOLD
    max_tiles: int = 8
    total_timeout_s: float = 600.0
    tile_inference: bool = False

    def validate(self) -> None:
        if self.max_pages < 1:
            raise ValueError("max_pages must be >= 1")
        if not 36 <= self.raster_dpi <= 600:
            raise ValueError("raster_dpi must be between 36 and 600")
        if self.max_tiles < 1:
            raise ValueError("max_tiles must be >= 1")
        if self.total_timeout_s < 0:
            raise ValueError("total_timeout_s must be >= 0")
        if self.max_vlm_pages is not None and int(self.max_vlm_pages) < 0:
            raise ValueError("max_vlm_pages must be >= 0")
        if not 0.0 <= self.vlm_threshold <= 1.0:
            raise ValueError("vlm_threshold must be within [0, 1]")


class _PdfTempWorkspace:
    """Random, request-private workspace with deterministic idempotent cleanup."""

    def __init__(self, root: str | Path | None = None) -> None:
        self._root = Path(root) if root is not None else None
        self.path: Path | None = None
        self.created: list[Path] = []
        self.cleaned_count = 0
        self._pending: set[Path] = set()

    def __enter__(self) -> _PdfTempWorkspace:
        if self._root is not None:
            self._root.mkdir(parents=True, exist_ok=True)
        self.path = Path(
            tempfile.mkdtemp(prefix="uvie_pdf_pages_", dir=str(self._root) if self._root else None)
        )
        return self

    def create_page_file(self, page_number: int) -> Path:
        if self.path is None:
            raise RuntimeError("PDF temporary workspace is not open")
        fd, name = tempfile.mkstemp(prefix=f"page_{page_number}_", suffix=".png", dir=self.path)
        os.close(fd)
        path = Path(name)
        self.created.append(path)
        self._pending.add(path)
        return path

    def discard(self, path: Path | None) -> None:
        if path is None or path not in self._pending:
            return
        try:
            if path.exists():
                path.unlink()
                self.cleaned_count += 1
        except OSError:
            # Cleanup remains best effort and is reported honestly by counts.
            pass
        self._pending.discard(path)

    def cleanup(self) -> None:
        for path in list(self._pending):
            self.discard(path)
        if self.path is not None:
            try:
                if self.path.exists():
                    self.path.rmdir()
            except OSError:
                pass

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.cleanup()


@dataclasses.dataclass
class _RunContext:
    resolved: Path
    options: PdfAnalysisOptions
    ingested: dict[str, Any]
    started: float
    deadline: float | None
    workspace: _PdfTempWorkspace
    source_asset: MediaAsset
    source_record: Evidence
    source_hash: str | None
    identity_root: str
    stable_identity: bool
    prepared: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    page_results: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    warnings: list[str] = dataclasses.field(default_factory=list)
    overrun_pages: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    scores: dict[int, float] = dataclasses.field(default_factory=dict)
    vlm_selection: dict[int, str] = dataclasses.field(default_factory=dict)
    vlm_budget: int = 0
    timed_out: bool = False


class PDFAnalysisService:
    """Analyze one PDF through bounded, sequential, evidence-producing stages."""

    def __init__(
        self,
        perceive_page: PagePerception,
        *,
        ingestor: PdfIngestor | None = None,
        raster_signals: Callable[[str], dict[str, float]] | None = None,
        ram_check: Callable[[int], tuple[bool, str]] = check_ram_available,
        temp_root: str | Path | None = None,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
        max_raster_pixels: int = DEFAULT_MAX_RASTER_PIXELS,
    ) -> None:
        self._page_perception = perceive_page
        self._ingestor = ingestor or PdfIngestor()
        self._raster_signals = raster_signals or _raster_complexity_signals
        self._ram_check = ram_check
        self._temp_root = temp_root
        self._max_file_bytes = int(max_file_bytes)
        self._max_raster_pixels = int(max_raster_pixels)

    def analyze(
        self,
        source: str | Path,
        *,
        question: str | None = None,
        page_range: str | None = None,
        max_pages: int = 20,
        raster_dpi: int = 150,
        max_vlm_pages: int | None = None,
        vlm_threshold: float = VLM_COMPLEXITY_THRESHOLD,
        max_tiles: int = 8,
        total_timeout_s: float = 600.0,
        tile_inference: bool = False,
    ) -> dict[str, Any]:
        """Return the established PDF result dictionary plus additive lineage."""
        options = PdfAnalysisOptions(
            question=question,
            page_range=page_range,
            max_pages=max_pages,
            raster_dpi=raster_dpi,
            max_vlm_pages=max_vlm_pages,
            vlm_threshold=vlm_threshold,
            max_tiles=max_tiles,
            total_timeout_s=total_timeout_s,
            tile_inference=tile_inference,
        )
        options.validate()
        resolved = self._validate_source(Path(source))
        started = time.perf_counter()
        deadline = (
            time.monotonic() + options.total_timeout_s if options.total_timeout_s > 0 else None
        )
        try:
            # Bounded ingestion: pages beyond max_pages are never extracted.
            ingested = self._ingestor.ingest(
                str(resolved), page_range=page_range, max_pages=max_pages
            )
        except Exception as exc:
            raise PdfAnalysisError(
                PDF_PARSE_FAILED.code, PDF_PARSE_FAILED.message, PDF_PARSE_FAILED.retryable
            ) from exc

        try:
            with _PdfTempWorkspace(self._temp_root) as workspace:
                context = self._new_context(
                    resolved, options, ingested, started, deadline, workspace
                )
                self._prepare_pages(context)
                self._route_vlm(context)
                self._check_ram(context)
                self._process_pages(context)
        except PdfAnalysisError:
            raise
        except OSError as exc:
            raise PdfAnalysisError(
                RESOURCE_LIMIT.code,
                "Temporary PDF resources could not be created or managed safely.",
                RESOURCE_LIMIT.retryable,
            ) from exc
        return self._aggregate(context)

    # ---- Input and run identity ---------------------------------------------

    def _validate_source(self, resolved: Path) -> Path:
        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError("PDF not found.")
        if resolved.suffix.lower() != ".pdf":
            raise ValueError("Not a PDF file.")
        size = resolved.stat().st_size
        if size > self._max_file_bytes:
            raise PdfAnalysisError(
                MEDIA_LIMIT_EXCEEDED.code,
                f"PDF size {size} bytes exceeds the {self._max_file_bytes} byte limit.",
                MEDIA_LIMIT_EXCEEDED.retryable,
            )
        return resolved

    def _new_context(
        self,
        resolved: Path,
        options: PdfAnalysisOptions,
        ingested: dict[str, Any],
        started: float,
        deadline: float | None,
        workspace: _PdfTempWorkspace,
    ) -> _RunContext:
        initial_asset = MediaAsset(
            source_name=resolved.name, mime_type="application/pdf", storage_ref=str(resolved)
        )
        source_hash = asset_source_hash(initial_asset)
        stable_identity = source_hash is not None
        identity_root = source_hash or str(uuid.uuid4())
        asset = dataclasses.replace(initial_asset, asset_id=_identity_uuid(identity_root, "asset"))
        source_record = source_evidence(asset, kind="pdf_source", method="pdf_ingest")
        source_record = dataclasses.replace(
            source_record, evidence_id=_identity_uuid(identity_root, "source")
        )
        context = _RunContext(
            resolved=resolved,
            options=options,
            ingested=ingested,
            started=started,
            deadline=deadline,
            workspace=workspace,
            source_asset=asset,
            source_record=source_record,
            source_hash=source_hash,
            identity_root=identity_root,
            stable_identity=stable_identity,
        )
        selected = ingested.get("selected_pages", [])
        if len(selected) > options.max_pages:
            context.warnings.append(
                f"Page limit applied: processing {options.max_pages} of "
                f"{len(selected)} selected pages."
            )
        if int(ingested.get("page_count", 0)) == 0:
            context.warnings.append("PDF contains no pages.")
        return context

    # ---- Phase 1: deterministic preparation ---------------------------------

    def _prepare_pages(self, context: _RunContext) -> None:
        for page_info in context.ingested.get("pages", []):
            context.prepared.append(self._prepare_page(context, page_info))

    def _prepare_page(
        self,
        context: _RunContext,
        page_info: dict[str, Any],
    ) -> dict[str, Any]:
        page_number = int(page_info["page_number"])
        classification = page_info.get("page_type", "uncertain")
        native_text = page_info.get("native_text") or ""
        page_record = self._page_record(context, page_info)
        native_records = self._native_records(context, page_info, page_record)
        item: dict[str, Any] = {
            "pinfo": page_info,
            "page_number": page_number,
            "classification": classification,
            "native_text": native_text,
            "native_blocks": self._native_blocks(page_info, native_records),
            "native_records": native_records,
            "page_record": page_record,
            "native_extraction_error": page_info.get("extraction_error"),
            "raster": None,
            "raster_width": None,
            "raster_height": None,
            "signals": None,
            "score": 0.0,
            "raster_error": None,
            "evidence_records": [],
        }
        if classification in ("scanned", "mixed", "uncertain"):
            try:
                raster, width, height = self._rasterize(context, page_number)
                item["raster"] = raster
                item["raster_width"] = width
                item["raster_height"] = height
                item["signals"] = self._raster_signals(str(raster))
                item["score"] = _vlm_complexity_score(
                    item["signals"],
                    image_area_ratio=float(page_info.get("image_area_ratio") or 0.0),
                    drawing_count=int(page_info.get("drawing_count") or 0),
                    text_length=len(native_text),
                )
            except Exception as exc:  # noqa: BLE001 - page failure is preserved
                item["raster_error"] = _stage_error("Rasterization or complexity analysis", exc)
        return item

    def _rasterize(self, context: _RunContext, page_number: int) -> tuple[Path, int, int]:
        path = context.workspace.create_page_file(page_number)
        try:
            width, height = self._ingestor.render_page(
                str(context.resolved),
                page_number,
                raster_dpi=context.options.raster_dpi,
                output_path=str(path),
                max_raster_pixels=self._max_raster_pixels,
            )
            return path, width, height
        except PdfRasterLimitError as exc:
            raise PdfAnalysisError(exc.code, exc.message, exc.retryable) from exc

    # ---- Phase 2: selective VLM routing -------------------------------------

    def _route_vlm(self, context: _RunContext) -> None:
        options = context.options
        context.vlm_budget = _vlm_page_budget(len(context.prepared), options.max_vlm_pages)
        context.scores = {
            item["page_number"]: item["score"]
            for item in context.prepared
            if item["raster"] is not None
        }
        context.vlm_selection = _select_vlm_pages(
            context.scores,
            budget=context.vlm_budget,
            question=options.question,
            threshold=options.vlm_threshold,
        )
        if options.question and not context.vlm_selection and context.prepared:
            self._select_question_fallback(context)

    def _select_question_fallback(self, context: _RunContext) -> None:
        if context.vlm_budget <= 0:
            return
        fallback = context.prepared[0]
        if fallback["raster"] is None:
            try:
                raster, width, height = self._rasterize(context, fallback["page_number"])
                fallback["raster"] = raster
                fallback["raster_width"] = width
                fallback["raster_height"] = height
            except Exception as exc:  # noqa: BLE001 - recorded per page
                fallback["raster_error"] = _stage_error("Rasterization", exc)
        if fallback["raster"] is not None:
            context.vlm_selection[fallback["page_number"]] = (
                "selected to answer the question (highest-value page)"
            )

    def _check_ram(self, context: _RunContext) -> None:
        ram_ok, message = self._ram_check(1000)
        if not ram_ok:
            raise PdfAnalysisError("RAM_INSUFFICIENT", message, True)
        if "CAUTION" in message:
            context.warnings.append(message)

    # ---- Phase 3: sequential per-page perception ----------------------------

    def _process_pages(self, context: _RunContext) -> None:
        for index, item in enumerate(context.prepared):
            page_start = time.perf_counter()
            remaining_ms = (
                round((context.deadline - page_start) * 1000, 1)
                if context.deadline is not None
                else None
            )
            try:
                result = self._process_page(context, item, remaining_ms)
                self._finish_page_timing(context, item, result, page_start, remaining_ms)
                self._attach_lineage(context, item, result, page_start)
                context.page_results.append(result)
            finally:
                # Rendered content is needed only for this page's perception.
                context.workspace.discard(item["raster"])

            elapsed = time.perf_counter() - context.started
            if elapsed > context.options.total_timeout_s and index < len(context.prepared) - 1:
                context.timed_out = True
                context.warnings.append(
                    f"Document time budget of {context.options.total_timeout_s:g}s exceeded after "
                    f"page {item['page_number']} "
                    f"(elapsed {elapsed:.2f}s, overrun "
                    f"{(elapsed - context.options.total_timeout_s) * 1000:.0f} ms); "
                    f"remaining pages were skipped. The overrun is the tail of "
                    f"an in-flight VLM request that could not be cancelled."
                )

    def _process_page(
        self, context: _RunContext, item: dict[str, Any], remaining_ms: float | None
    ) -> dict[str, Any]:
        page_number = item["page_number"]
        page_info = item["pinfo"]
        classification = item["classification"]
        page_warnings: list[str] = []
        page_errors: list[str] = (
            [item["native_extraction_error"]] if item["native_extraction_error"] else []
        )
        result: dict[str, Any] = {
            "page_number": page_number,
            "width": page_info.get("width"),
            "height": page_info.get("height"),
            "rotation": page_info.get("rotation", 0),
            "classification": classification,
            "native_text": item["native_text"],
            "native_text_block_count": len(item["native_blocks"]),
            "image_count": page_info.get("image_count", 0),
            "drawing_count": page_info.get("drawing_count", 0),
            "image_area_ratio": page_info.get("image_area_ratio", 0.0),
            "processing_profile": None,
            "complexity_score": item["score"],
            "perception": None,
            "text_blocks": [],
            "vlm": {"policy": "never", "used": False, "reason": None},
            "status": "completed",
            "warnings": page_warnings,
            "errors": page_errors,
            "timing_ms": {},
        }
        if context.timed_out:
            self._skip_page(result, remaining_ms)
        elif classification == "digital" and item["raster"] is None:
            result["processing_profile"] = "native_text_only"
            result["text_blocks"] = item["native_blocks"]
            result["vlm"] = {
                "policy": "never",
                "used": False,
                "reason": "digital page: native text extraction only, no rasterization",
            }
        elif item["raster_error"]:
            result["processing_profile"] = "page_preparation_failed"
            result["status"] = "failed"
            page_errors.append(item["raster_error"])
            page_warnings.append(
                "Rasterization or complexity analysis failed; page was not processed visually."
            )
        else:
            self._perceive_page(context, item, result)
        return result

    @staticmethod
    def _skip_page(result: dict[str, Any], remaining_ms: float | None) -> None:
        result["processing_profile"] = "skipped_timeout"
        result["status"] = "skipped"
        result["timing_ms"] = {
            "page_processing_ms": 0.0,
            "budget_remaining_before_ms": remaining_ms,
            "crossed_deadline": False,
            "skipped_before_start": True,
        }
        result["warnings"].append("Skipped: document time budget exhausted.")
        result["vlm"] = {
            "policy": "never",
            "used": False,
            "reason": "skipped: document time budget exhausted",
        }

    def _perceive_page(
        self, context: _RunContext, item: dict[str, Any], result: dict[str, Any]
    ) -> None:
        options = context.options
        page_number = item["page_number"]
        classification = item["classification"]
        use_vlm = page_number in context.vlm_selection
        reason = self._vlm_reason(context, page_number, use_vlm)
        result["processing_profile"] = f"{classification}+image_pipeline" + (
            "+vlm" if use_vlm else ""
        )
        try:
            from PIL import Image

            with Image.open(item["raster"]) as image:
                width, height = image.size
            asset = MediaAsset(
                source_name=item["raster"].name,
                mime_type="image/png",
                width=width,
                height=height,
                storage_ref=str(item["raster"]),
            )
            perception, _legacy = self._page_perception(
                asset,
                options.question if use_vlm else None,
                run_ocr=classification in ("scanned", "uncertain"),
                vlm_policy="auto" if use_vlm else "never",
                max_tiles=options.max_tiles,
                vlm_reason=reason,
                tiles=options.tile_inference and use_vlm,
                deadline=context.deadline,
            )
            text_blocks = list(perception.get("text_blocks") or [])
            if classification in ("mixed", "digital"):
                # Native text is authoritative; avoid double-counting OCR.
                text_blocks = item["native_blocks"] + text_blocks
                perception["text_blocks"] = text_blocks
            result["perception"] = perception
            result["text_blocks"] = text_blocks
            result["vlm"] = perception.get("vlm")
        except Exception as exc:  # noqa: BLE001 - preserve other valid pages
            result["processing_profile"] = f"{classification}+failed"
            result["status"] = "failed"
            result["errors"].append(_stage_error("Image pipeline", exc))
            result["warnings"].append("Image pipeline failed for page.")

    @staticmethod
    def _vlm_reason(context: _RunContext, page_number: int, use_vlm: bool) -> str:
        if use_vlm:
            return context.vlm_selection[page_number]
        if page_number in context.scores:
            score = context.scores[page_number]
            if score < context.options.vlm_threshold:
                return (
                    f"visual complexity {score:.2f} < threshold {context.options.vlm_threshold:.2f}"
                )
            return (
                f"VLM budget of {context.vlm_budget} page(s) exhausted by higher-complexity pages"
            )
        return "page was not scored for visual complexity"

    @staticmethod
    def _finish_page_timing(
        context: _RunContext,
        item: dict[str, Any],
        result: dict[str, Any],
        page_start: float,
        remaining_ms: float | None,
    ) -> None:
        if result["timing_ms"].get("skipped_before_start"):
            return
        page_ms = round((time.perf_counter() - page_start) * 1000, 1)
        result["timing_ms"] = {
            "page_processing_ms": page_ms,
            "budget_remaining_before_ms": remaining_ms,
        }
        if remaining_ms is not None and page_ms > remaining_ms:
            result["timing_ms"]["crossed_deadline"] = True
            context.overrun_pages.append(
                {
                    "page_number": item["page_number"],
                    "page_processing_ms": page_ms,
                    "budget_remaining_before_ms": remaining_ms,
                    "overrun_ms": round(page_ms - remaining_ms, 1),
                }
            )
        else:
            result["timing_ms"]["crossed_deadline"] = False

    # ---- Evidence and provenance --------------------------------------------

    def _page_record(self, context: _RunContext, info: dict[str, Any]) -> Evidence:
        page_number = int(info["page_number"])
        return Evidence(
            evidence_id=_identity_uuid(context.identity_root, f"page:{page_number}"),
            kind="pdf_page",
            asset_ref=context.source_asset.asset_id,
            coordinates={
                "space": "pdf_points",
                "width": info.get("width"),
                "height": info.get("height"),
                "rotation": info.get("rotation", 0),
                "page_index": page_number - 1,
            },
            method="pdf_page",
            parent_evidence_ids=[context.source_record.str_id],
        )

    def _native_records(
        self, context: _RunContext, info: dict[str, Any], page: Evidence
    ) -> list[Evidence]:
        page_number = int(info["page_number"])
        records: list[Evidence] = []
        for index, span in enumerate(info.get("text_spans") or []):
            records.append(
                Evidence(
                    evidence_id=_identity_uuid(
                        context.identity_root, f"page:{page_number}:native:{index}"
                    ),
                    kind="pdf_text",
                    asset_ref=context.source_asset.asset_id,
                    coordinates={"space": "pdf_points", "bbox": span.get("bbox")},
                    text_excerpt=span.get("text", ""),
                    method="pymupdf_native_text",
                    parent_evidence_ids=[page.str_id],
                )
            )
        return records

    @staticmethod
    def _native_blocks(info: dict[str, Any], records: list[Evidence]) -> list[dict[str, Any]]:
        page_number = int(info["page_number"])
        blocks: list[dict[str, Any]] = []
        for index, span in enumerate(info.get("text_spans") or []):
            record = records[index]
            blocks.append(
                {
                    "block_id": f"pdf-p{page_number}-s{index}",
                    "text": span.get("text", ""),
                    "bbox": span.get("bbox"),
                    "font": span.get("font"),
                    "size": span.get("size"),
                    "source": "pdf_native",
                    "engine": "pymupdf",
                    "confidence": None,
                    "status": "extracted",
                    "coordinate_space": "pdf_points",
                    "evidence_id": record.str_id,
                    "parent_evidence_ids": list(record.parent_evidence_ids),
                }
            )
        return blocks

    def _raster_record(
        self, context: _RunContext, item: dict[str, Any], page: Evidence
    ) -> Evidence:
        page_number = item["page_number"]
        return Evidence(
            evidence_id=_identity_uuid(
                context.identity_root,
                f"page:{page_number}:raster:{context.options.raster_dpi}",
            ),
            kind="page_image",
            asset_ref=context.source_asset.asset_id,
            coordinates={
                "space": "pixel",
                "width": item["raster_width"],
                "height": item["raster_height"],
            },
            method="pymupdf_rasterize",
            parent_evidence_ids=[page.str_id],
        )

    def _ocr_records(
        self, context: _RunContext, item: dict[str, Any], parent: Evidence
    ) -> list[Evidence]:
        page_number = item["page_number"]
        records: list[Evidence] = []
        ocr_blocks = [
            block
            for block in item.get("result", {}).get("text_blocks", [])
            if block.get("source") == "ocr"
        ]
        for index, block in enumerate(ocr_blocks):
            records.append(
                Evidence(
                    evidence_id=_identity_uuid(
                        context.identity_root,
                        f"page:{page_number}:ocr:{context.options.raster_dpi}:{index}",
                    ),
                    kind="ocr_text",
                    asset_ref=context.source_asset.asset_id,
                    coordinates={"space": "pixel", "bbox": block.get("bbox")},
                    text_excerpt=block.get("text", ""),
                    method=str(block.get("engine") or "ocr"),
                    parent_evidence_ids=[parent.str_id],
                )
            )
        return records

    def _attach_lineage(
        self,
        context: _RunContext,
        item: dict[str, Any],
        result: dict[str, Any],
        page_start: float,
    ) -> None:
        item["result"] = result
        page = item["page_record"]
        records: list[Evidence] = [page, *item["native_records"]]
        raster_record: Evidence | None = None
        if item["raster"] is not None:
            raster_record = self._raster_record(context, item, page)
            records.append(raster_record)
        records.extend(self._ocr_records(context, item, raster_record or page))
        item["evidence_records"] = records

        result["evidence_id"] = page.str_id
        result["parent_evidence_ids"] = normalize_parent_ids(page.parent_evidence_ids, self_id=page)
        result["evidence"] = [evidence_to_dict(record) for record in records]
        result["provenance"] = provenance_to_dict(self._page_provenance(context, item, page_start))
        result["evidence_validation"] = _validate_evidence(records)

    def _page_provenance(
        self, context: _RunContext, item: dict[str, Any], page_start: float
    ) -> Any:
        result = item["result"]
        profile = result.get("processing_profile")
        method = (
            "pdf_native_text_extraction"
            if profile == "native_text_only"
            else ("pdf_page_perception" if result.get("perception") else "pdf_page_extraction")
        )
        return build_provenance(
            engine="pymupdf",
            method=method,
            adapter="PdfIngestor",
            coordinate_space=CoordinateSpace.PDF_POINTS,
            source_hash=context.source_hash,
            duration_ms=(time.perf_counter() - page_start) * 1000,
            parent_evidence_ids=[item["page_record"]],
            transformation_history=_page_transformations(item),
        )

    # ---- Document aggregation -----------------------------------------------

    def _aggregate(self, context: _RunContext) -> dict[str, Any]:
        options = context.options
        pages = context.page_results
        classifications = {
            kind: sum(1 for page in pages if page["classification"] == kind)
            for kind in ("digital", "scanned", "mixed", "uncertain")
        }
        failed_pages = [page["page_number"] for page in pages if page.get("errors")]
        skipped_pages = [
            page["page_number"]
            for page in pages
            if page.get("processing_profile") == "skipped_timeout"
        ]
        errors = [
            {"page_number": page["page_number"], "messages": page["errors"]}
            for page in pages
            if page.get("errors")
        ]
        page_limit_applied = len(context.ingested.get("selected_pages", [])) > options.max_pages
        overall = _overall_status(pages, failed_pages, skipped_pages, page_limit_applied)
        vlm_pages = sorted(
            page["page_number"] for page in pages if (page.get("vlm") or {}).get("used")
        )
        tiled_pages = sorted(
            page["page_number"]
            for page in pages
            if ((page.get("vlm") or {}).get("tiles") or {}).get("executed")
        )
        tiles_processed = sum(
            len(((page.get("vlm") or {}).get("tiles") or {}).get("tiles_succeeded") or [])
            for page in pages
        )
        tiles_failed = sum(
            len(((page.get("vlm") or {}).get("tiles") or {}).get("tiles_failed") or [])
            for page in pages
        )
        elapsed_s = time.perf_counter() - context.started
        records = [context.source_record]
        for item in context.prepared:
            records.extend(item["evidence_records"])
        return {
            "schema_version": "2.0",
            "source": str(context.resolved),
            "metadata": context.ingested.get("metadata", {}),
            "page_count": context.ingested.get("page_count", 0),
            "selected_pages": context.ingested.get("selected_pages", []),
            "processed_pages": len(pages),
            "page_classifications": classifications,
            "pages": pages,
            "overall_status": overall,
            "failed_pages": failed_pages,
            "skipped_pages": skipped_pages,
            "warnings": context.warnings,
            "errors": errors,
            "vlm_usage": self._vlm_usage(context, vlm_pages),
            "resource": self._resource_result(
                context, elapsed_s, tiled_pages, tiles_processed, tiles_failed, page_limit_applied
            ),
            "timing_ms": {"total_ms": round(elapsed_s * 1000, 1)},
            "summary": (
                f"Processed {len(pages)} of {context.ingested.get('page_count', 0)} pages: "
                f"{classifications['digital']} digital, "
                f"{classifications['scanned']} scanned, "
                f"{classifications['mixed']} mixed, "
                f"{classifications['uncertain']} uncertain; "
                f"VLM used on {len(vlm_pages)} page(s)."
            ),
            "evidence_identity": {
                "stable": context.stable_identity,
                "basis": "source_sha256" if context.stable_identity else "per_run",
            },
            "source_evidence": evidence_to_dict(context.source_record),
            "evidence": [evidence_to_dict(record) for record in records],
            "provenance": provenance_to_dict(self._document_provenance(context, elapsed_s)),
            "evidence_validation": _validate_evidence(records),
        }

    @staticmethod
    def _vlm_usage(context: _RunContext, vlm_pages: list[int]) -> dict[str, Any]:
        options = context.options
        return {
            "policy": "selective",
            "threshold": options.vlm_threshold,
            "budget": context.vlm_budget,
            "pages_scored": len(context.scores),
            "pages_with_vlm": vlm_pages,
            "selection": {str(k): v for k, v in sorted(context.vlm_selection.items())},
            "scores": {str(k): v for k, v in sorted(context.scores.items())},
        }

    def _resource_result(
        self,
        context: _RunContext,
        elapsed_s: float,
        tiled_pages: list[int],
        tiles_processed: int,
        tiles_failed: int,
        page_limit_applied: bool,
    ) -> dict[str, Any]:
        options = context.options
        overrun_ms = round(max(0.0, elapsed_s - options.total_timeout_s) * 1000, 1)
        return {
            "sequential": True,
            "max_pages": options.max_pages,
            "raster_dpi": options.raster_dpi,
            "max_tiles": options.max_tiles,
            "tile_inference": options.tile_inference,
            "tiles_processed": tiles_processed,
            "tiles_failed": tiles_failed,
            "tiled_pages": tiled_pages,
            "total_timeout_s": options.total_timeout_s,
            "timeout_triggered": context.timed_out,
            "deadline_exceeded": elapsed_s > options.total_timeout_s,
            "deadline_overrun_ms": overrun_ms,
            "deadline": {
                "enabled": context.deadline is not None,
                "enforced_at": "page boundary",
                "overrun_ms": overrun_ms,
                "overrun_pages": context.overrun_pages,
                "cause": (
                    "an in-flight VLM request cannot be interrupted; the "
                    "overrun is the remainder of that request"
                    if context.overrun_pages
                    else None
                ),
            },
            "cancellation_supported": False,
            "cancellation": {
                "supported": False,
                "simulated": False,
                "inspected": [
                    "adapters/models/ollama_adapter.py: analyze_image -> "
                    "httpx.Client.post('/api/generate', stream=False)",
                    "httpx.Timeout(total=timeout_seconds, connect=10s)",
                ],
                "reason": (
                    "httpx exposes no in-flight interrupt for a synchronous "
                    "request; aborting it would mean closing the shared "
                    "client (breaking subsequent pages) or adding a second "
                    "worker, which this phase forbids."
                ),
                "bound": (
                    "each request is bounded by models.ollama.timeout_seconds "
                    "(default 180s); that timeout is the upper bound on a document run"
                ),
                "partial_results_preserved": True,
            },
            "temp_files_created": len(context.workspace.created),
            "temp_files_cleaned": context.workspace.cleaned_count,
            "max_file_bytes": self._max_file_bytes,
            "max_raster_pixels": self._max_raster_pixels,
            "page_limit_applied": page_limit_applied,
        }

    def _document_provenance(self, context: _RunContext, elapsed_s: float) -> Any:
        transformations: list[str] = []
        if any(not item["native_extraction_error"] for item in context.prepared):
            transformations.append("native_text_extraction")
        if any(item["raster"] is not None for item in context.prepared):
            transformations.append(f"page_rasterization:raster_dpi={context.options.raster_dpi}")
        if any(page.get("perception") is not None for page in context.page_results):
            transformations.append("page_image_perception")
        if any(
            block.get("source") == "ocr"
            for page in context.page_results
            for block in page.get("text_blocks", [])
        ):
            transformations.append("ocr_extraction")
        if any((page.get("vlm") or {}).get("used") for page in context.page_results):
            transformations.append("vlm_image_analysis")
        return build_provenance(
            engine="pymupdf",
            method="pdf_document_analysis",
            adapter="PdfIngestor",
            coordinate_space=CoordinateSpace.PDF_POINTS,
            source_hash=context.source_hash,
            duration_ms=elapsed_s * 1000,
            parent_evidence_ids=[context.source_record],
            transformation_history=transformations,
        )


# ---- Deterministic helpers ---------------------------------------------------


def _identity_uuid(root: str, qualifier: str) -> uuid.UUID:
    """Stable identity derived from actual source content, or a per-run root."""
    return uuid.uuid5(_PDF_IDENTITY_NAMESPACE, f"{root}:{qualifier}")


def _stage_error(stage: str, exc: Exception) -> str:
    if isinstance(exc, PdfAnalysisError):
        return exc.message
    # Never expose raw exception text, filesystem paths or stack traces.
    return f"{stage} failed ({type(exc).__name__})."


def _page_transformations(item: dict[str, Any]) -> list[str]:
    transformations: list[str] = []
    if not item["native_extraction_error"]:
        transformations.append("native_text_extraction")
    if item["raster"] is not None:
        transformations.append("page_rasterization")
    result = item["result"]
    if result.get("perception") is not None:
        transformations.append("page_image_perception")
    if any(block.get("source") == "ocr" for block in result.get("text_blocks", [])):
        transformations.append("ocr_extraction")
    if (result.get("vlm") or {}).get("used"):
        transformations.append("vlm_image_analysis")
    return transformations


def _validate_evidence(records: list[Evidence]) -> list[dict[str, Any]]:
    return [
        {
            "evidence_id": result.evidence_id,
            "is_valid": result.is_valid,
            "is_eligible": result.is_eligible,
            "violation_count": len(result.violations),
        }
        for result in EvidenceValidator().validate_collection(records)
    ]


def _overall_status(
    pages: list[dict[str, Any]],
    failed_pages: list[int],
    skipped_pages: list[int],
    page_limit_applied: bool,
) -> str:
    if pages and len(failed_pages) == len(pages):
        return "failed"
    if failed_pages or skipped_pages or page_limit_applied:
        return "partial"
    return "completed"


def _raster_complexity_signals(storage_ref: str) -> dict[str, float]:
    """Measure cheap, deterministic visual-complexity signals from a raster."""
    from PIL import Image, ImageChops, ImageFilter, ImageStat

    with Image.open(storage_ref) as img:
        rgb = img.convert("RGB")
        rgb.thumbnail((256, 256))
        gray = rgb.convert("L")
        r, g, b = rgb.split()
        d1 = ImageStat.Stat(ImageChops.difference(r, g)).mean[0]
        d2 = ImageStat.Stat(ImageChops.difference(g, b)).mean[0]
        colourfulness = float(d1 + d2) / 2.0
        edges = gray.filter(ImageFilter.FIND_EDGES)
        edge_mean = float(ImageStat.Stat(edges).mean[0])
        edge_density = min(edge_mean / 255.0 * 4.0, 1.0)
        gray_stat = ImageStat.Stat(gray)
        contrast = float(gray_stat.stddev[0]) / 128.0
        histogram = gray.histogram()
        total = sum(histogram) or 1
        ink_ratio = sum(histogram[:200]) / total
    return {
        "colourfulness": round(colourfulness, 3),
        "edge_density": round(edge_density, 4),
        "contrast": round(contrast, 4),
        "ink_ratio": round(ink_ratio, 4),
    }


def _vlm_complexity_score(
    signals: dict[str, float] | None,
    *,
    image_area_ratio: float,
    drawing_count: int,
    text_length: int,
) -> float:
    """Combine page evidence into a 0..1 score for VLM necessity."""
    signals = signals or {}
    image_term = min(max(image_area_ratio, 0.0) / 0.5, 1.0)
    colour_term = min(signals.get("colourfulness", 0.0) / 20.0, 1.0)
    vector_term = min(max(drawing_count, 0) / 20.0, 1.0)
    sparse_text_term = 1.0 - min(max(text_length, 0) / 800.0, 1.0)
    edge_term = min(signals.get("edge_density", 0.0) / 0.15, 1.0)
    score = (
        0.30 * image_term
        + 0.30 * colour_term
        + 0.15 * vector_term
        + 0.15 * sparse_text_term
        + 0.10 * edge_term
    )
    return round(min(max(score, 0.0), 1.0), 4)


def _vlm_page_budget(page_count: int, requested: int | None) -> int:
    """Resolve the selective VLM page budget without sending every page."""
    if requested is not None and requested >= 0:
        budget = int(requested)
    else:
        budget = max(1, math.ceil(page_count * VLM_MAX_PAGE_FRACTION))
    if page_count > 1:
        budget = min(budget, page_count - 1)
    return max(0, budget)


def _select_vlm_pages(
    scores: dict[int, float], *, budget: int, question: str | None, threshold: float
) -> dict[int, str]:
    """Choose which pages get VLM inference, with a reason per page."""
    if budget <= 0:
        return {}
    eligible = [(page, score) for page, score in scores.items() if score >= threshold]
    eligible.sort(key=lambda item: (-item[1], item[0]))
    selected = {
        page: f"visual complexity {score:.2f} >= threshold {threshold:.2f}"
        for page, score in eligible[:budget]
    }
    if not selected and question and scores:
        top_page, top_score = max(scores.items(), key=lambda item: (item[1], -item[0]))
        selected[top_page] = (
            f"highest-complexity page ({top_score:.2f}) selected to answer the question"
        )
    return selected
