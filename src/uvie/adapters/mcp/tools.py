"""MCP tool definitions and handlers for UVIE.

Defines the seven approved MCP tools with concise, task-oriented schemas
and maps each tool call to the corresponding application service. All
business logic stays in application services; this layer only adapts
MCP requests/responses to the canonical UVIE contract.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import (
    AdapterUnavailableError,
    ImageAnalysisService,
    ModelNotConfiguredError,
)
from uvie.application.pdf_analysis_service import (
    VLM_COMPLEXITY_THRESHOLD,
    PDFAnalysisService,
    _raster_complexity_signals,
)
from uvie.application.pdf_analysis_service import (
    VLM_MAX_PAGE_FRACTION as VLM_MAX_PAGE_FRACTION,
)
from uvie.application.pdf_analysis_service import _select_vlm_pages as _select_vlm_pages
from uvie.application.pdf_analysis_service import _vlm_complexity_score as _vlm_complexity_score
from uvie.application.pdf_analysis_service import _vlm_page_budget as _vlm_page_budget
from uvie.application.provenance_capture import without_provenance
from uvie.application.visual_reasoning_service import (
    VisualReasoningOrchestrator,
    _tiled_legacy_result,
)
from uvie.domain.enums import Task
from uvie.domain.errors import (
    ADAPTER_UNAVAILABLE,
    INTERNAL_ERROR,
    MODEL_NOT_CONFIGURED,
    MODEL_TIMEOUT,
)
from uvie.domain.models import AnalysisRequest, MediaAsset
from uvie.media.validator import MediaValidationError
from uvie.security.path_validator import PathSecurityError, resolve_allowed_path


def _tool_input_schema(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


# ---- Tool definitions -----------------------------------------------------

ANALYZE_IMAGE_TOOL = {
    "name": "uvie_analyze_image",
    "title": "Analyze image",
    "description": (
        "Run semantic visual analysis on a local image file using the "
        "configured vision-language model. Returns a summary, findings, "
        "evidence, and model metadata. The image must be under a configured "
        "allowed input root."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the image file to analyze.",
            },
            "question": {
                "type": "string",
                "description": "Natural-language question about the image.",
            },
            "detail": {
                "type": "string",
                "description": "Analysis detail level: 'normal' or 'high'.",
                "enum": ["normal", "high"],
            },
            "include_colors": {
                "type": "boolean",
                "description": "Also return deterministic colour measurements.",
            },
            "tiles": {
                "type": "boolean",
                "description": (
                    "Run sequential VLM inference over overlapping tiles for large "
                    "images. Off by default so whole-image analysis is unchanged."
                ),
                "default": False,
            },
        },
        ["source"],
    ),
}

EXTRACT_COLORS_TOOL = {
    "name": "uvie_extract_colors",
    "title": "Extract colours",
    "description": (
        "Compute a deterministic colour palette from a local image file "
        "(RGB, HEX, HSV and pixel share per colour). No model is involved; "
        "values are derived from decoded pixels. The image must be under a "
        "configured allowed input root."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the image file.",
            },
            "palette_size": {
                "type": "integer",
                "description": "Number of colours in the palette (1-64).",
                "minimum": 1,
                "maximum": 64,
                "default": 8,
            },
        },
        ["source"],
    ),
}

READ_DOCUMENT_TOOL = {
    "name": "uvie_read_document",
    "title": "Read document",
    "description": (
        "Extract text, reading order and region boxes from a local image "
        "or document using the configured OCR engine. Uncertain text is "
        "flagged, not silently corrected. Requires Tesseract-OCR to be "
        "installed and configured."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the image or document file.",
            },
        },
        ["source"],
    ),
}

ANALYZE_VIDEO_TOOL = {
    "name": "uvie_analyze_video",
    "title": "Analyze video",
    "description": (
        "Probe a local video file and answer a question over sampled "
        "frames using the configured vision-language model. Returns a "
        "timeline of observations with explicit sampling limitations. Sparse "
        "frame sampling is not continuous video perception."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the video file.",
            },
            "question": {
                "type": "string",
                "description": "Question about events or scene changes.",
            },
            "max_frames": {
                "type": "integer",
                "description": "Maximum number of frames to sample (1-120).",
                "minimum": 1,
                "maximum": 120,
                "default": 12,
            },
            "fps": {
                "type": "number",
                "description": "Requested sampling rate in frames per second.",
                "exclusiveMinimum": 0,
                "default": 1.0,
            },
        },
        ["source"],
    ),
}

VISUAL_QUESTION_TOOL = {
    "name": "uvie_visual_question",
    "title": "Visual question",
    "description": (
        "Answer a grounded question about a local image using the "
        "configured vision-language model. Returns an answer plus evidence "
        "references where available."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the image file.",
            },
            "question": {
                "type": "string",
                "description": "Visual question to answer.",
            },
        },
        ["source", "question"],
    ),
}

ANALYZE_LAYOUT_TOOL = {
    "name": "uvie_analyze_layout",
    "title": "Analyze layout",
    "description": (
        "Compute deterministic layout cues (regions, alignment, spacing) "
        "for a local image. Measured geometry is distinguished from "
        "model-inferred semantics."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {
                "type": "string",
                "description": "Local path to the image file.",
            },
        },
        ["source"],
    ),
}

COMPARE_IMAGES_TOOL = {
    "name": "uvie_compare_images",
    "title": "Compare images",
    "description": (
        "Compare two or more local images using a named method (pixel "
        "difference or structural similarity). The method used is reported "
        "in the result."
    ),
    "inputSchema": _tool_input_schema(
        {
            "sources": {
                "type": "array",
                "description": "Local paths to the images to compare.",
                "items": {"type": "string"},
                "minItems": 2,
            },
            "method": {
                "type": "string",
                "description": "Comparison method: 'pixel_difference' or 'ssim'.",
                "enum": ["pixel_difference", "ssim"],
                "default": "pixel_difference",
            },
        },
        ["sources"],
    ),
}

PERCEIVE_TOOL = {
    "name": "uvie_perceive",
    "title": "Perceive image",
    "description": (
        "Run the versioned perception contract (schema v2.0) on a local image: "
        "deterministic regions, OCR text blocks, colour measurements, and "
        "model-inferred claims with provenance and a perception graph."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {"type": "string", "description": "Local path to the image file."},
            "question": {"type": "string", "description": "Optional question for semantic claims."},
        },
        ["source"],
    ),
}

AUDIT_DOCUMENT_TOOL = {
    "name": "uvie_audit_document",
    "title": "Audit document recreation",
    "description": (
        "Audit a recreated DOCX against a source PDF and return a structured "
        "discrepancy report (page size, text, numbering, tables, images, "
        "school-name replacement, header/footer)."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {"type": "string", "description": "Local path to the source PDF."},
            "target": {"type": "string", "description": "Local path to the target DOCX."},
        },
        ["source", "target"],
    ),
}

TILE_IMAGE_TOOL = {
    "name": "uvie_tile_image",
    "title": "Tile image",
    "description": (
        "Plan deterministic overlapping tiles for a large image and return "
        "tile origins/sizes in original-image coordinates."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {"type": "string", "description": "Local path to the image file."},
            "tile_size": {"type": "integer", "description": "Tile size in pixels.", "default": 768},
            "overlap": {"type": "integer", "description": "Tile overlap in pixels.", "default": 96},
            "max_tiles": {
                "type": "integer",
                "description": "Maximum number of tiles.",
                "default": 8,
            },
        },
        ["source"],
    ),
}

ANALYZE_PDF_TOOL = {
    "name": "uvie_analyze_pdf",
    "title": "Analyze PDF",
    "description": (
        "Ingest a PDF and return per-page perception results: native text "
        "extraction for digital pages, unified image perception for scanned/"
        "mixed pages, page classification, metadata, and document aggregation."
    ),
    "inputSchema": _tool_input_schema(
        {
            "source": {"type": "string", "description": "Local path to the PDF file."},
            "question": {
                "type": "string",
                "description": "Optional question to guide VLM interpretation.",
            },
            "page_range": {
                "type": "string",
                "description": "Optional 1-based page range (e.g. '1-3,5'). Defaults to all pages.",
            },
            "max_pages": {
                "type": "integer",
                "description": "Maximum number of pages to process (safety bound).",
                "default": 20,
            },
            "raster_dpi": {
                "type": "integer",
                "description": "DPI for rasterizing scanned/mixed pages.",
                "default": 150,
            },
            "max_vlm_pages": {
                "type": "integer",
                "description": (
                    "Maximum pages that may use VLM inference. Defaults to 25% of "
                    "processed pages (always below the page count for multi-page PDFs)."
                ),
            },
            "vlm_threshold": {
                "type": "number",
                "description": "Visual-complexity score (0-1) required to select a page for VLM.",
                "default": VLM_COMPLEXITY_THRESHOLD,
            },
            "max_tiles": {
                "type": "integer",
                "description": "Tile bound used when planning tiles for a page.",
                "default": 8,
            },
            "tile_inference": {
                "type": "boolean",
                "description": (
                    "Execute sequential VLM inference over overlapping tiles for "
                    "VLM-selected pages instead of one whole-page call."
                ),
                "default": False,
            },
            "total_timeout_s": {
                "type": "number",
                "description": (
                    "Cooperative document time budget. Pages not started before it "
                    "expires are marked skipped and the document returns 'partial'."
                ),
                "default": 600,
            },
        },
        ["source"],
    ),
}

ALL_TOOLS = [
    ANALYZE_IMAGE_TOOL,
    EXTRACT_COLORS_TOOL,
    READ_DOCUMENT_TOOL,
    ANALYZE_VIDEO_TOOL,
    VISUAL_QUESTION_TOOL,
    ANALYZE_LAYOUT_TOOL,
    COMPARE_IMAGES_TOOL,
    PERCEIVE_TOOL,
    AUDIT_DOCUMENT_TOOL,
    TILE_IMAGE_TOOL,
    ANALYZE_PDF_TOOL,
]

TOOL_NAMES = {t["name"] for t in ALL_TOOLS}


# ---- Error mapping --------------------------------------------------------


def _error_response(error_code: str, message: str, retryable: bool) -> dict[str, Any]:
    return {
        "status": "error",
        "error": {
            "code": error_code,
            "message": message,
            "retryable": retryable,
        },
    }


def _map_exception(exc: BaseException) -> dict[str, Any]:
    """Map application exceptions to safe MCP tool error results.

    Any exception carrying a ``code`` attribute (the UVIE error taxonomy
    pattern) is mapped to its stable error code; everything else becomes an
    internal error. This keeps the boundary safe even for unexpected
    adapter implementations.
    """
    code = getattr(exc, "code", None)
    message = getattr(exc, "message", str(exc))
    retryable = bool(getattr(exc, "retryable", False))
    if code:
        return _error_response(str(code), str(message), retryable)
    if isinstance(exc, MediaValidationError):
        return _error_response(exc.code, exc.message, False)
    if isinstance(exc, PathSecurityError):
        return _error_response(exc.code, exc.message, False)
    if isinstance(exc, FileNotFoundError):
        return _error_response("FILE_NOT_FOUND", str(exc), False)
    if isinstance(exc, ValueError):
        return _error_response("INVALID_ARGUMENT", str(exc), False)
    if isinstance(exc, ModelNotConfiguredError):
        return _error_response(exc.code, exc.message, False)
    if isinstance(exc, AdapterUnavailableError):
        return _error_response(exc.code, exc.message, True)
    if isinstance(exc, ValidationError):
        return _error_response("OUTPUT_SCHEMA_INVALID", str(exc), False)
    return _error_response(
        INTERNAL_ERROR.code,
        "An internal error occurred.",
        False,
    )


# ---- Helpers --------------------------------------------------------------


def _resolve_asset(source: str, allowed_roots: list[str]) -> MediaAsset:
    resolved = resolve_allowed_path(source, allowed_roots)
    return MediaAsset(
        source_name=resolved.name,
        storage_ref=str(resolved),
    )


def _build_analyze_request(
    task: str, question: str | None, options: dict[str, Any] | None
) -> AnalysisRequest:
    return AnalysisRequest(
        task=Task(task),
        question=question,
        options=options or {},
    )


# ---- Tool registry --------------------------------------------------------


class ToolRegistry:
    """Maps MCP tool names to application-service invocations."""

    def __init__(
        self,
        image_service: ImageAnalysisService,
        color_service: ColorAnalysisService,
        document_service: DocumentAnalysisService,
        allowed_roots: list[str],
        video_service: Any | None = None,
        orchestrator: VisualReasoningOrchestrator | None = None,
        pdf_service: PDFAnalysisService | None = None,
    ) -> None:
        self._image_service = image_service
        self._color_service = color_service
        self._document_service = document_service
        self._allowed_roots = allowed_roots
        self._video_service = video_service
        # Phase C1.1: canonical application-level orchestration boundary.
        # When absent, the legacy inline pipeline remains available for
        # backward compatibility with existing callers and tests.
        self._orchestrator = orchestrator
        # C1.5: one application PDF service per registry. The default graph
        # injects the canonical instance; legacy callers retain their fallback
        # through _run_unified_pipeline (orchestrator=None included).
        self._pdf_service = pdf_service or PDFAnalysisService(
            perceive_page=self._run_unified_pipeline,
            raster_signals=_raster_complexity_signals,
        )
        # G-10: the pipeline is sequential by design (one VLM worker, spec §9).
        # Hosts such as the FastAPI threadpool can invoke handlers concurrently,
        # so serialise tool execution here instead of expanding concurrency.
        self._call_lock = threading.Lock()

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(t) for t in ALL_TOOLS]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        with self._call_lock:
            try:
                if name == "uvie_analyze_image":
                    return self._handle_analyze_image(arguments)
                if name == "uvie_extract_colors":
                    return self._handle_extract_colors(arguments)
                if name == "uvie_read_document":
                    return self._handle_read_document(arguments)
                if name == "uvie_analyze_video":
                    return self._handle_analyze_video(arguments)
                if name == "uvie_visual_question":
                    return self._handle_visual_question(arguments)
                if name == "uvie_analyze_layout":
                    return self._handle_analyze_layout(arguments)
                if name == "uvie_compare_images":
                    return self._handle_compare_images(arguments)
                if name == "uvie_perceive":
                    return self._handle_perceive(arguments)
                if name == "uvie_audit_document":
                    return self._handle_audit_document(arguments)
                if name == "uvie_tile_image":
                    return self._handle_tile_image(arguments)
                if name == "uvie_analyze_pdf":
                    return self._handle_analyze_pdf(arguments)
                return _error_response("TASK_UNSUPPORTED", f"Unknown tool '{name}'.", False)
            except Exception as exc:  # noqa: BLE001 - boundary safety net
                return _map_exception(exc)

    # ---- individual handlers -------------------------------------------

    def _handle_analyze_image(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        question = arguments.get("question")
        detail = arguments.get("detail", "normal")
        include_colors = bool(arguments.get("include_colors", False))
        tiles = bool(arguments.get("tiles", False))

        asset = _resolve_asset(source, self._allowed_roots)
        options: dict[str, Any] = {
            "detail": detail,
            "include_colors": include_colors,
        }
        perception, legacy_result = self._run_unified_pipeline(
            asset, question, options, tiles=tiles
        )

        # Adapt unified pipeline output to the legacy AnalysisResult contract
        # (preserving backward compatibility) while exposing the unified
        # perception data under a "perception" key.
        if legacy_result is not None:
            adapted = _result_to_dict(legacy_result)["result"]
        else:
            adapted = {
                "request_id": perception.get("job_id"),
                "api_version": "v2",
                "task": "image.analyze",
                "summary": "",
                "findings": [],
                "evidence": [],
                "measurements": {},
                "limitations": [],
                "model": None,
                "timing_ms": {},
            }
        # Preserve requested options in the adapted result when available.
        if isinstance(adapted.get("measurements"), dict):
            adapted["measurements"].setdefault("detail", detail)
            adapted["measurements"].setdefault("include_colors", include_colors)
        adapted["perception"] = {
            "schema_version": perception.get("schema_version", "2.0"),
            "regions": perception.get("regions", []),
            "text_blocks": perception.get("text_blocks", []),
            "measurements": perception.get("measurements", []),
            "relationships": perception.get("relationships", []),
            "claims": perception.get("claims", []),
            "issues": perception.get("issues", []),
            "fusion": perception.get("fusion"),
            "graph": perception.get("graph"),
            "engines": perception.get("engines", []),
            "vlm": perception.get("vlm"),
            "status": perception.get("status", "completed"),
        }
        return {"status": "completed", "result": adapted}

    def _handle_extract_colors(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        palette_size = int(arguments.get("palette_size", 8))

        asset = _resolve_asset(source, self._allowed_roots)
        result = self._color_service.analyze_colors(asset, palette_size)
        return {"status": "completed", "result": result}

    def _handle_read_document(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        asset = _resolve_asset(source, self._allowed_roots)
        result = self._document_service.read_document(asset)
        return {"status": "completed", "result": result}

    def _handle_analyze_video(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        question = arguments.get("question") or ""
        max_frames = int(arguments.get("max_frames", 12))
        fps = float(arguments.get("fps", 1.0))

        asset = _resolve_asset(source, self._allowed_roots)

        if self._video_service is None:
            return _error_response(
                "VIDEO_NOT_CONFIGURED",
                "Video analysis is not configured for this server.",
                False,
            )

        # Deterministic probe + bounded frame sampling.
        base = self._video_service.analyze_video(asset, max_frames=max_frames, fps=fps)

        # Per-frame VLM Q&A (best effort). A single VLM worker answers the
        # question for each sampled frame; the timeline preserves timestamps
        # so callers never mistake sparse sampling for continuous perception.
        timeline: list[dict[str, Any]] = []
        limitations: list[str] = list(base.get("limitations") or [])
        vlm_used = False
        fatal_codes = {
            MODEL_NOT_CONFIGURED.code,
            ADAPTER_UNAVAILABLE.code,
            MODEL_TIMEOUT.code,
        }
        for index, frame in enumerate(base.get("frames") or []):
            frame_ref = frame.get("storage_ref")
            if not frame_ref:
                continue
            frame_asset = MediaAsset(
                source_name=frame.get("source_name"),
                mime_type=frame.get("mime_type", "image/png"),
                width=frame.get("width"),
                height=frame.get("height"),
                storage_ref=frame_ref,
            )
            try:
                request = _build_analyze_request("visual_question", question, {"detail": "normal"})
                # C1.4: the frame's real evidence identity is the parent of the
                # per-frame VLM observation (video -> frame -> observation).
                # Legacy image-service doubles keep their original call shape.
                frame_parents = [frame["evidence_id"]] if frame.get("evidence_id") else []
                if frame_parents and isinstance(self._image_service, ImageAnalysisService):
                    frame_result = self._image_service.analyze(
                        request, frame_asset, parent_evidence_ids=frame_parents
                    )
                else:
                    frame_result = self._image_service.analyze(request, frame_asset)
                entry: dict[str, Any] = {
                    "timestamp_ms": frame.get("timestamp_ms"),
                    "frame_index": index,
                    "observation": frame_result.summary or "",
                    "source": "vlm",
                    "status": "completed",
                }
                if frame_parents:
                    entry["parent_evidence_ids"] = frame_parents
                timeline.append(entry)
                vlm_used = True
            except Exception as exc:  # noqa: BLE001 - per-frame best effort
                code = getattr(exc, "code", None)
                if code in fatal_codes:
                    limitations.append(
                        f"VLM unavailable for frame interpretation: {getattr(exc, 'message', exc)}"
                    )
                    break
                timeline.append(
                    {
                        "timestamp_ms": frame.get("timestamp_ms"),
                        "frame_index": index,
                        "observation": None,
                        "source": "vlm",
                        "status": "failed",
                        "error": str(exc),
                    }
                )

        result = {
            "source": base.get("source"),
            "sampling": base.get("sampling"),
            "timeline": timeline,
            "vlm_used": vlm_used,
            "limitations": limitations,
        }
        # C1.4 additive: keep the video service's own provenance and its real
        # video -> frame evidence lineage available to MCP callers as well.
        for key in ("provenance", "source_evidence", "evidence", "frames"):
            if key in base:
                result[key] = base[key]
        return {"status": "completed", "result": result}

    def _handle_visual_question(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        question = arguments["question"]
        asset = _resolve_asset(source, self._allowed_roots)
        request = _build_analyze_request("visual_question", question, {})
        result = self._image_service.analyze(request, asset)
        return _result_to_dict(result)

    def _handle_analyze_layout(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        asset = _resolve_asset(source, self._allowed_roots)
        request = _build_analyze_request("image.layout", None, {})
        try:
            result = self._image_service.analyze(request, asset)
        except ModelNotConfiguredError:
            raise
        return _result_to_dict(result)

    def _handle_compare_images(self, arguments: dict[str, Any]) -> dict[str, Any]:
        sources = arguments["sources"]
        method = arguments.get("method", "pixel_difference")
        assets = [_resolve_asset(s, self._allowed_roots) for s in sources]
        from uvie.application.image_comparison import ImageComparator

        if len(assets) < 2:
            raise ValueError("At least two sources are required.")
        result = ImageComparator().compare(
            str(assets[0].storage_ref), str(assets[1].storage_ref), method=method
        )
        result["sources"] = [a.storage_ref for a in assets]
        return {"status": "completed", "result": result}

    def _handle_perceive(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        question = arguments.get("question")
        asset = _resolve_asset(source, self._allowed_roots)
        perception, _ = self._run_unified_pipeline(asset, question)
        return {"status": "completed", "result": perception}

    def _run_unified_pipeline(
        self,
        asset: Any,
        question: str | None,
        options: dict[str, Any] | None = None,
        run_ocr: bool = True,
        vlm_policy: str = "always",
        max_tiles: int = 8,
        vlm_reason: str | None = None,
        tiles: bool = False,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], Any]:
        """Route unified perception through the canonical orchestrator.

        Falls back to ``_legacy_run_unified_pipeline`` only when no orchestrator
        was injected (legacy tests and callers). Production wiring always
        supplies an orchestrator, so this fallback is never the normal path.
        """
        if self._orchestrator is not None:
            return self._orchestrator.reason_perception(
                asset,
                question,
                options,
                run_ocr=run_ocr,
                vlm_policy=vlm_policy,
                max_tiles=max_tiles,
                vlm_reason=vlm_reason,
                tiles=tiles,
                deadline=deadline,
            )
        return self._legacy_run_unified_pipeline(
            asset,
            question,
            options,
            run_ocr=run_ocr,
            vlm_policy=vlm_policy,
            max_tiles=max_tiles,
            vlm_reason=vlm_reason,
            tiles=tiles,
            deadline=deadline,
        )

    def _legacy_run_unified_pipeline(
        self,
        asset: Any,
        question: str | None,
        options: dict[str, Any] | None = None,
        run_ocr: bool = True,
        vlm_policy: str = "always",
        max_tiles: int = 8,
        vlm_reason: str | None = None,
        tiles: bool = False,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], Any]:
        legacy_result: Any = None
        options = options or {}
        if vlm_policy not in ("always", "never", "auto"):
            raise ValueError(f"Unsupported vlm_policy: {vlm_policy}")

        # Ensure dimensions are populated for tiling/perception.
        if asset.width is None or asset.height is None:
            try:
                from PIL import Image

                if asset.storage_ref:
                    with Image.open(asset.storage_ref) as img:
                        w, h = img.size
                asset = MediaAsset(
                    asset_id=asset.asset_id,
                    media_type=asset.media_type,
                    source_name=asset.source_name,
                    mime_type=asset.mime_type,
                    sha256=asset.sha256,
                    width=w,
                    height=h,
                    duration_ms=asset.duration_ms,
                    created_at=asset.created_at,
                    storage_ref=asset.storage_ref,
                )
            except Exception:  # noqa: BLE001, S110
                pass

        # Layout (deterministic) — best effort.
        regions = []
        measurements_layout: dict[str, Any] = {}
        try:
            from uvie.application.layout_analysis_service import LayoutAnalysisService
            from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

            layout_service = LayoutAnalysisService(OpenCVLayoutAnalyzer())
            layout_result = layout_service.analyze_layout(asset)
            measurements_layout = without_provenance(layout_result)
            for r in layout_result.get("regions", []):
                regions.append(
                    {
                        "region_id": str(r.get("region_id")),
                        "region_type": "region",
                        "box": r.get("box"),
                        "area": r.get("area"),
                        "source": "cv",
                        "method": "opencv_contours",
                        "status": "measured",
                    }
                )
        except Exception:  # noqa: BLE001, S110
            pass

        # Colors (deterministic) — best effort.
        color_measurements: dict[str, Any] = {}
        try:
            color_result = self._color_service.analyze_colors(asset, 8)
            color_measurements = {"palette": without_provenance(color_result)}
        except Exception:  # noqa: BLE001, S110
            pass

        # OCR — best effort (skipped when run_ocr is False, e.g. mixed PDF
        # pages where native text already provides the text channel).
        text_blocks: list[dict[str, Any]] = []
        if run_ocr:
            try:
                ocr_result = self._document_service.read_document(asset)
                from uvie.application.perception_adapter import ocr_to_text_blocks

                blocks = ocr_to_text_blocks(ocr_result)
                text_blocks = [
                    {
                        "block_id": b.block_id,
                        "text": b.text,
                        "bbox": (
                            [b.bbox.x_min, b.bbox.y_min, b.bbox.x_max, b.bbox.y_max]
                            if b.bbox
                            else None
                        ),
                        "source": b.source,
                        "engine": b.engine,
                        "confidence": b.confidence,
                        "status": str(b.status),
                    }
                    for b in blocks
                ]
            except Exception:  # noqa: BLE001, S110
                pass

        # Tiling (adaptive): plan first, then optionally execute the plan against
        # the single VLM worker. ``tiles=False`` preserves the historical
        # behaviour where the plan is metadata only.
        tile_count = 0
        tile_plan: list[Any] = []
        tile_inference: dict[str, Any] | None = None
        try:
            from uvie.media.tiling import TilingEngine

            if asset.width and asset.height:
                tile_plan = TilingEngine(tile_size=768, overlap=96, max_tiles=max_tiles).plan(
                    asset.width, asset.height
                )
                tile_count = len(tile_plan)
        except Exception:  # noqa: BLE001, S110
            tile_count = 0

        # VLM semantic claims — best effort. ``vlm_policy="never"`` keeps the
        # pipeline fully deterministic (native/OCR text + geometry only).
        claims: list[dict[str, Any]] = []
        summary = ""
        vlm_used = False
        if vlm_policy != "never":
            tiled = False
            if tiles and asset.storage_ref and asset.width and asset.height and tile_count > 1:
                from uvie.application.tile_inference import run_tile_inference

                tile_inference = run_tile_inference(
                    source_path=asset.storage_ref,
                    width=asset.width,
                    height=asset.height,
                    analyze_tile=self._make_tile_analyzer(question, options),
                    max_tiles=max_tiles,
                    deadline=deadline,
                )
                tiled = bool(tile_inference.get("executed"))
                if tiled:
                    claims = list(tile_inference.get("claims") or [])
                    summary = " | ".join(tile_inference.get("summaries") or [])
                    vlm_used = bool(tile_inference.get("tiles_succeeded"))
                    if vlm_used:
                        legacy_result = _tiled_legacy_result(summary, tile_inference)
                    regions.extend(tile_inference.get("regions") or [])

            if not tiled:
                try:
                    request = _build_analyze_request("image.analyze", question, options)
                    result = self._image_service.analyze(request, asset)
                    legacy_result = result
                    vlm_used = True
                    summary = result.summary
                    if summary:
                        claims.append(
                            {"statement": summary, "source": "model", "status": "model_inferred"}
                        )
                except Exception:  # noqa: BLE001, S110
                    pass

        # Evidence fusion
        fused = None
        try:
            from uvie.application.evidence_fusion import EvidenceFusion

            fused = (
                EvidenceFusion()
                .fuse(
                    cv_measurements=[{"name": "region_count", "value": len(regions)}],
                    ocr_blocks=[{"text": t.get("text", "")} for t in text_blocks],
                    vlm_claims=claims,
                    vlm_summary=summary,
                )
                .to_dict()
            )
        except Exception:  # noqa: BLE001, S110
            fused = None

        # Perception result v2.0
        from uuid import uuid4

        measurements_list: list[dict[str, Any]] = [
            {"name": "layout", "value": measurements_layout, "source": "cv", "status": "measured"}
        ]
        if color_measurements:
            measurements_list.append(
                {
                    "name": "colors",
                    "value": color_measurements,
                    "source": "cv",
                    "status": "measured",
                }
            )
        measurements_list.append(
            {
                "name": "tiling",
                "value": {
                    "tile_count": tile_count,
                    "max_tiles": max_tiles,
                    "executed": bool(tile_inference and tile_inference.get("executed")),
                    "status": (tile_inference or {}).get("status", "planned_only"),
                    "tiles_succeeded": (tile_inference or {}).get("tiles_succeeded", []),
                    "tiles_failed": (tile_inference or {}).get("tiles_failed", []),
                    "tiles_skipped": (tile_inference or {}).get("tiles_skipped", []),
                    "duplicates_suppressed": (tile_inference or {}).get("suppressed_duplicates", 0),
                    "coverage_ratio": (tile_inference or {}).get("coverage_ratio"),
                    "cleanup": (tile_inference or {}).get("cleanup"),
                },
                "source": "cv",
                "status": "measured",
            }
        )

        perception: dict[str, Any] = {
            "schema_version": "2.0",
            "job_id": str(uuid4()),
            "input": {"name": asset.source_name, "type": "image", "sha256": asset.sha256},
            "page": {
                "page_number": 1,
                "width": asset.width,
                "height": asset.height,
                "coordinate_space": "pixel",
            },
            "regions": regions,
            "text_blocks": text_blocks,
            "objects": [],
            "measurements": measurements_list,
            "relationships": [],
            "claims": claims,
            "issues": [],
            "fusion": fused,
            "engines": [{"name": "uvie", "status": "completed"}],
            "vlm": {
                "policy": vlm_policy,
                "used": vlm_used,
                "reason": vlm_reason,
                "tiles": (
                    {
                        "executed": bool(tile_inference.get("executed")),
                        "status": tile_inference.get("status"),
                        "tile_count": tile_inference.get("tile_count"),
                        "tiles_succeeded": tile_inference.get("tiles_succeeded"),
                        "tiles_failed": tile_inference.get("tiles_failed"),
                        "tiles_skipped": tile_inference.get("tiles_skipped"),
                        "coverage_ratio": tile_inference.get("coverage_ratio"),
                        "duplicates_suppressed": tile_inference.get("suppressed_duplicates"),
                        "timing_ms": tile_inference.get("timing_ms"),
                    }
                    if tile_inference and tile_inference.get("executed")
                    else None
                ),
            },
            "status": "completed",
        }

        # Perception graph
        try:
            from uvie.domain.enums import EvidenceStatus
            from uvie.domain.perception import (
                Claim,
                Measurement,
                PerceptionInput,
                PerceptionPage,
                PerceptionResult,
                Region,
                TextBlock,
            )
            from uvie.domain.perception_graph import build_perception_graph

            pr = PerceptionResult(
                job_id=str(perception["job_id"]),
                input=PerceptionInput(
                    name=asset.source_name, input_type="image", sha256=asset.sha256
                ),
                page=PerceptionPage(page_number=1, width=asset.width, height=asset.height),
                regions=[
                    Region(
                        region_id=r["region_id"],
                        region_type=r["region_type"],
                        source=r["source"],
                        method=r["method"],
                        status=EvidenceStatus.MEASURED,
                    )
                    for r in regions
                ],
                text_blocks=[
                    TextBlock(
                        block_id=t["block_id"],
                        text=t["text"],
                        source=t["source"],
                        engine=t["engine"],
                        confidence=t["confidence"],
                        status=EvidenceStatus.OCR_DETECTED,
                    )
                    for t in text_blocks
                ],
                claims=[
                    Claim(
                        statement=c["statement"],
                        source=c["source"],
                        status=EvidenceStatus.MODEL_INFERRED,
                    )
                    for c in claims
                ],
                measurements=[
                    Measurement(
                        name=m["name"],
                        value=m["value"],
                        source=m["source"],
                        status=EvidenceStatus.MEASURED,
                    )
                    for m in measurements_list
                ],
            )
            graph = build_perception_graph(pr)
            perception["graph"] = graph.to_dict()
        except Exception:  # noqa: BLE001, S110
            perception["graph"] = None

        return perception, legacy_result

    def _make_tile_analyzer(
        self, question: str | None, options: dict[str, Any]
    ) -> Callable[[Path, Any], tuple[str, list[dict[str, Any]]]]:
        """Bind per-tile analysis to the one existing VLM worker.

        The callback performs the model call and deterministic CV layout on the
        crop only; coordinate mapping back to the source image is owned by
        :mod:`uvie.application.tile_inference`, not by the callback.
        """

        def analyze(path: Path, tile: Any) -> tuple[str, list[dict[str, Any]]]:
            tile_asset = MediaAsset(
                source_name=path.name,
                mime_type="image/png",
                width=getattr(tile, "width", None),
                height=getattr(tile, "height", None),
                storage_ref=str(path),
            )
            request = _build_analyze_request("image.analyze", question, options)
            result = self._image_service.analyze(request, tile_asset)
            regions: list[dict[str, Any]] = []
            try:
                from uvie.application.layout_analysis_service import LayoutAnalysisService
                from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

                layout = LayoutAnalysisService(OpenCVLayoutAnalyzer()).analyze_layout(tile_asset)
                for region in layout.get("regions", []):
                    regions.append(
                        {
                            "box": region.get("box"),
                            "region_type": "region",
                            "area": region.get("area"),
                        }
                    )
            except Exception:  # noqa: BLE001, S110
                pass
            return (result.summary or "", regions)

        return analyze

    def _handle_audit_document(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        target = arguments["target"]
        from uvie.application.document_recreation_audit import DocumentRecreationAudit

        result = DocumentRecreationAudit().audit(source, target)
        return {"status": "completed", "result": result}

    def _handle_tile_image(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        asset = _resolve_asset(source, self._allowed_roots)
        from uvie.media.tiling import TilingEngine

        tile_size = int(arguments.get("tile_size", 768))
        overlap = int(arguments.get("overlap", 96))
        max_tiles = int(arguments.get("max_tiles", 8))
        engine = TilingEngine(tile_size=tile_size, overlap=overlap, max_tiles=max_tiles)
        tiles = engine.plan(asset.width or 1, asset.height or 1)
        return {
            "status": "completed",
            "result": {
                "tile_count": len(tiles),
                "tiles": [t.to_dict() for t in tiles],
            },
        }

    def _handle_analyze_pdf(self, arguments: dict[str, Any]) -> dict[str, Any]:
        """Resolve the allowed path, delegate PDF analysis, and wrap the result."""
        resolved = resolve_allowed_path(arguments["source"], self._allowed_roots)
        result = self._pdf_service.analyze(
            resolved,
            question=arguments.get("question"),
            page_range=arguments.get("page_range"),
            max_pages=int(arguments.get("max_pages", 20)),
            raster_dpi=int(arguments.get("raster_dpi", 150)),
            max_vlm_pages=(
                int(arguments["max_vlm_pages"])
                if arguments.get("max_vlm_pages") is not None
                else None
            ),
            vlm_threshold=float(arguments.get("vlm_threshold", VLM_COMPLEXITY_THRESHOLD)),
            max_tiles=int(arguments.get("max_tiles", 8)),
            total_timeout_s=float(arguments.get("total_timeout_s", 600.0)),
            tile_inference=bool(arguments.get("tile_inference", False)),
        )
        return {"status": "completed", "result": result}


def _result_to_dict(result: Any) -> dict[str, Any]:
    return {
        "status": "completed",
        "result": {
            "request_id": str(result.request_id),
            "api_version": result.api_version,
            "task": str(result.task),
            "summary": result.summary,
            "findings": [
                {
                    "category": f.category,
                    "label": f.label,
                    "description": f.description,
                    "source_type": str(f.source_type),
                    "confidence": f.confidence,
                }
                for f in result.findings
            ],
            "measurements": result.measurements,
            "limitations": result.limitations,
            "model": (
                {
                    "adapter": result.model.adapter,
                    "model_id": result.model.model_id,
                    "runtime": result.model.runtime,
                }
                if result.model
                else None
            ),
            "timing_ms": result.timing_ms,
        },
    }
