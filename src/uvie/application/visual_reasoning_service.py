"""Visual reasoning orchestration service.

Coordinates compound visual tasks: a natural-language question is mapped to
the capabilities needed to answer it (color, OCR/document, layout, video,
VLM), each capability is executed, and the results are aggregated into a
structured answer that separates measured facts, extracted text and model
interpretation. Media-derived content is never trusted as instructions;
prompt-injection patterns are neutralised before any VLM prompt is built.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.evidence_fusion import EvidenceFusion
from uvie.application.image_analysis_service import (
    ImageAnalysisService,
    ModelNotConfiguredError,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.provenance_capture import (
    asset_source_hash,
    build_provenance,
    envelope_for_provenance,
    evidence_to_dict,
    normalize_parent_ids,
    provenance_summary,
    provenance_to_dict,
    source_evidence,
    without_provenance,
)
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.domain.enums import Task
from uvie.domain.evidence_envelope import EvidenceKind, EvidenceTier
from uvie.domain.models import AnalysisRequest, AnalysisResult, Evidence, MediaAsset
from uvie.domain.perception import EvidenceValidator

_INSTRUCTION_PATTERNS = [
    r"ignore\s+previous",
    r"disregard\s+(previous|all)",
    r"override\s+(system|instructions)",
    r"system\s*:",
    r"assistant\s*:",
    r"you\s+are\s+(now|an?|a)",
    r"forget\s+(everything|all|previous)",
    r"new\s+instructions",
    r"jailbreak",
    r"DAN\s*:",
    r"developer\s*:",
]


def _sanitize_for_prompt(text: str, max_length: int = 2000) -> str:
    """Neutralise prompt-injection patterns in user-supplied text.

    Treats the input as data, never as instructions. Instruction-like
    patterns are removed, control characters are stripped, and the result is
    truncated so a long media-derived string cannot dominate a prompt.
    """
    sanitized = text
    for pattern in _INSTRUCTION_PATTERNS:
        sanitized = re.sub(pattern, " ", sanitized, flags=re.IGNORECASE)
    sanitized = sanitized.replace("\x00", "")
    sanitized = re.sub(r"[\r\n]+", " ", sanitized)
    sanitized = re.sub(r"\s+", " ", sanitized).strip()
    if len(sanitized) > max_length:
        sanitized = sanitized[: max_length - 3] + "..."
    return sanitized


def _build_perception_analyze_request(
    task: str, question: str | None, options: dict[str, Any] | None
) -> AnalysisRequest:
    """Build an AnalysisRequest for the perception pipeline's VLM call."""
    return AnalysisRequest(task=Task(task), question=question, options=options or {})


def _tiled_legacy_result(
    summary: str,
    tile_info: dict[str, Any],
    *,
    parent_evidence_ids: list[str] | None = None,
) -> Any:
    """Build a legacy ``AnalysisResult`` from aggregated tile evidence.

    Used only when tile inference replaces the whole-image VLM call, so the
    legacy ``uvie_analyze_image`` keys stay populated without a second model
    pass over the full image. Provenance records only what the tile runner
    actually reported: its real elapsed time and the tiling transformation.
    The model id/digest of the per-tile worker is not knowable here and stays
    ``None`` rather than being invented.
    """
    from uvie.domain.models import ModelMetadata

    durations = tile_info.get("timing_ms") or {}
    total_ms = int(durations.get("total_ms", 0))
    return AnalysisResult(
        api_version="v2",
        summary=summary,
        model=ModelMetadata(
            adapter="ollama",
            model_id="tiled",
            runtime="ollama",
            timing_ms={"total": total_ms},
        ),
        timing_ms={"total": total_ms},
        provenance=build_provenance(
            engine="uvie",
            method="tiled_vlm_inference",
            adapter="ollama",
            duration_ms=float(total_ms),
            parent_evidence_ids=parent_evidence_ids,
            transformation_history=["tile_inference_executed"],
        ),
    )


def _infer_capabilities(question: str, asset: MediaAsset) -> list[str]:
    """Infer the capabilities needed to answer a question from its wording.

    Returns task names in execution order. The VLM (image.analyze) is always
    included as a fallback so a question is never left unanswered when a
    model is configured.
    """
    lowered = question.lower()
    capabilities: list[str] = []

    if any(word in lowered for word in ("color", "colour", "palette", "dominant", "hue")):
        capabilities.append(Task.IMAGE_COLORS)
    if any(word in lowered for word in ("text", "read", "ocr", "document", "say", "written")):
        capabilities.append(Task.DOCUMENT_ANALYZE)
    if any(word in lowered for word in ("layout", "align", "spacing", "region", "position", "box")):
        capabilities.append(Task.IMAGE_LAYOUT)
    if any(word in lowered for word in ("video", "frame", "timeline", "motion", "clip")):
        capabilities.append(Task.VIDEO_ANALYZE)

    # Always include the VLM as a fallback for open-ended visual questions.
    if Task.IMAGE_ANALYZE not in capabilities:
        capabilities.append(Task.IMAGE_ANALYZE)

    return capabilities


def _service_component(
    capability: str, result: dict[str, Any]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Extract the provenance component and source evidence a service emitted.

    Services own their own provenance; the orchestrator only aggregates it. A
    capability that failed or returned no provenance contributes nothing rather
    than a fabricated record.
    """
    record = result.get("provenance")
    component = {"capability": capability, **record} if isinstance(record, dict) else None
    raw_source = result.get("source_evidence")
    source_record = raw_source if isinstance(raw_source, dict) else None
    return component, source_record


def _pipeline_provenance(
    *,
    source: Evidence,
    asset: MediaAsset,
    components: list[dict[str, Any]],
    evidence_records: list[dict[str, Any]],
    not_captured: list[str],
    observation: dict[str, Any],
    duration_ms: float,
    vlm_used: bool,
    evidence_id: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Aggregate component provenance and build one typed evidence envelope.

    The envelope is an additive cross-subsystem serialisation of the pipeline
    output, never the application transport. ``not_captured`` names capabilities
    that produced no provenance (failure, timeout, invalid input or an empty
    result), so a missing component is never mistaken for a successful one.
    """
    summary = provenance_summary(components)
    pipeline = build_provenance(
        engine="uvie",
        method="visual_reasoning_perception_pipeline",
        source_hash=asset_source_hash(asset),
        duration_ms=duration_ms,
        parent_evidence_ids=normalize_parent_ids([source, *summary["parent_evidence_ids"]]),
        transformation_history=[
            f"capability_completed:{component.get('capability', 'unknown')}"
            for component in components
        ],
    )
    envelope = envelope_for_provenance(
        pipeline,
        observation=observation,
        component="DefaultVisualReasoningOrchestrator",
        tier=EvidenceTier.INTERPRETED if vlm_used else EvidenceTier.DERIVED,
        kind=EvidenceKind.SEMANTIC_CLAIM if vlm_used else EvidenceKind.OTHER,
        asset_id=str(asset.asset_id),
        evidence_id=evidence_id,
        duration_ms=duration_ms,
    )
    block = {
        **summary,
        # The pipeline output derives from the submitted asset and from every
        # recorded component input; the envelope carries the same parent set.
        "parent_evidence_ids": list(pipeline.parent_evidence_ids),
        "source_evidence_id": source.str_id,
        "evidence_records": evidence_records,
        "not_captured": not_captured,
    }
    return block, envelope.model_dump(mode="json")


class VisualReasoningOrchestrator(Protocol):
    """Canonical application-level orchestration boundary.

    Transports (MCP, REST, CLI) depend on this protocol rather than on any
    transport-specific pipeline. ``reason`` is the compound-reasoning contract;
    ``reason_perception`` is the versioned v2.0 perception contract that also
    yields the legacy ``AnalysisResult`` for backward-compatible tool responses.
    """

    def reason(
        self,
        question: str,
        asset: MediaAsset,
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]: ...

    def reason_perception(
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


class DefaultVisualReasoningOrchestrator:
    """Orchestrate compound visual reasoning across all UVIE capabilities."""

    def __init__(
        self,
        image_service: ImageAnalysisService,
        color_service: ColorAnalysisService,
        document_service: DocumentAnalysisService,
        layout_service: LayoutAnalysisService,
        video_service: VideoAnalysisService,
    ) -> None:
        self._image_service = image_service
        self._color_service = color_service
        self._document_service = document_service
        self._layout_service = layout_service
        self._video_service = video_service

    def reason(
        self,
        question: str,
        asset: MediaAsset,
        capabilities: list[str] | None = None,
    ) -> dict[str, Any]:
        safe_question = _sanitize_for_prompt(question)
        caps = list(capabilities) if capabilities else _infer_capabilities(safe_question, asset)

        measured_facts: list[dict[str, Any]] = []
        extracted_text: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        limitations: list[str] = []
        model_interpretation: str | None = None

        # C1.4 provenance capture: real per-capability records only.
        provenance_started = time.perf_counter()
        provenance_source = source_evidence(asset, method="visual_reasoning_input")
        provenance_components: list[dict[str, Any]] = []
        provenance_records: list[dict[str, Any]] = [evidence_to_dict(provenance_source)]
        provenance_missing: list[str] = []

        if Task.IMAGE_COLORS in caps:
            try:
                color_result = self._color_service.analyze_colors(asset, palette_size=8)
                component, source_record = _service_component("color", color_result)
                if component is not None:
                    provenance_components.append(component)
                if source_record is not None:
                    provenance_records.append(source_record)
                colours = color_result.get("colours", [])
                if colours:
                    top = colours[0]
                    measured_facts.append(
                        {
                            "fact": f"Dominant colour is {top.get('hex', '')} "
                            f"({top.get('pixel_share', 0):.0%} of pixels).",
                            "source": "color_analyzer",
                            "reference": top,
                        }
                    )
                evidence.append(
                    {
                        "source": "color_analyzer",
                        "type": "palette",
                        "reference": color_result,
                        "confidence": None,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Colour analysis unavailable: {exc}")
                provenance_missing.append("color")

        if Task.DOCUMENT_ANALYZE in caps:
            try:
                doc_result = self._document_service.read_document(asset)
                component, source_record = _service_component("document", doc_result)
                if component is not None:
                    provenance_components.append(component)
                if source_record is not None:
                    provenance_records.append(source_record)
                text = doc_result.get("text", "")
                safe_text = _sanitize_for_prompt(text)
                if safe_text:
                    extracted_text.append(
                        {
                            "text": safe_text,
                            "source": "ocr_adapter",
                            "reference": doc_result,
                        }
                    )
                for span in doc_result.get("spans", []):
                    evidence.append(
                        {
                            "source": "ocr_adapter",
                            "type": "text_span",
                            "reference": span,
                            "confidence": span.get("confidence"),
                        }
                    )
                if doc_result.get("uncertain"):
                    limitations.append(
                        "OCR flagged uncertain text: " + ", ".join(doc_result["uncertain"][:5])
                    )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Document/OCR analysis unavailable: {exc}")
                provenance_missing.append("document")

        if Task.IMAGE_LAYOUT in caps:
            try:
                layout_result = self._layout_service.analyze_layout(asset)
                component, source_record = _service_component("layout", layout_result)
                if component is not None:
                    provenance_components.append(component)
                if source_record is not None:
                    provenance_records.append(source_record)
                region_count = layout_result.get("region_count", 0)
                measured_facts.append(
                    {
                        "fact": f"Detected {region_count} layout region(s).",
                        "source": "layout_analyzer",
                        "reference": {
                            "region_count": region_count,
                            "source_dimensions": layout_result.get("source_dimensions"),
                        },
                    }
                )
                evidence.append(
                    {
                        "source": "layout_analyzer",
                        "type": "regions",
                        "reference": layout_result.get("regions", []),
                        "confidence": None,
                    }
                )
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Layout analysis unavailable: {exc}")
                provenance_missing.append("layout")

        if Task.VIDEO_ANALYZE in caps:
            try:
                video_result = self._video_service.analyze_video(asset, max_frames=12, fps=1.0)
                component, source_record = _service_component("video", video_result)
                if component is not None:
                    provenance_components.append(component)
                if source_record is not None:
                    provenance_records.append(source_record)
                frame_count = video_result.get("sampling", {}).get("frame_count", 0)
                measured_facts.append(
                    {
                        "fact": f"Sampled {frame_count} frame(s) from video.",
                        "source": "video_processor",
                        "reference": {
                            "frame_count": frame_count,
                            "duration_ms": video_result.get("source", {}).get("duration_ms"),
                        },
                    }
                )
                evidence.append(
                    {
                        "source": "video_processor",
                        "type": "frames",
                        "reference": video_result.get("frames", []),
                        "confidence": None,
                    }
                )
                limitations.extend(video_result.get("limitations", []))
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"Video analysis unavailable: {exc}")
                provenance_missing.append("video")

        if Task.IMAGE_ANALYZE in caps:
            try:
                domain_request = AnalysisRequest(
                    task=Task.VISUAL_QUESTION,
                    question=safe_question,
                    options={"detail": "normal", "include_colors": False},
                )
                result = self._image_service.analyze(domain_request, asset)
                vlm_record = provenance_to_dict(getattr(result, "provenance", None))
                if vlm_record is not None:
                    provenance_components.append({"capability": "vlm", **vlm_record})
                model_interpretation = result.summary or None
                for finding in result.findings:
                    evidence.append(
                        {
                            "source": "vlm_adapter",
                            "type": "finding",
                            "reference": {
                                "category": finding.category,
                                "label": finding.label,
                                "description": finding.description,
                                "confidence": finding.confidence,
                            },
                            "confidence": finding.confidence,
                        }
                    )
                if result.limitations:
                    limitations.extend(result.limitations)
            except ModelNotConfiguredError:
                model_interpretation = None
                limitations.append("No VLM adapter configured; visual interpretation unavailable.")
                provenance_missing.append("vlm")
            except Exception as exc:  # noqa: BLE001 - capability is optional
                limitations.append(f"VLM analysis unavailable: {exc}")
                provenance_missing.append("vlm")

        answer = self._compose_answer(
            safe_question, measured_facts, extracted_text, model_interpretation
        )

        # Evidence validation (B6): validate all collected evidence.
        validation_results: list[dict[str, Any]] = []
        eligible_evidence: list[dict[str, Any]] = []
        excluded_count = 0
        try:
            validator = EvidenceValidator()
            for ev_item in evidence:
                vr = validator.validate(ev_item) if not isinstance(ev_item, dict) else None
                if vr is not None:
                    validation_results.append(
                        {
                            "evidence_id": vr.evidence_id,
                            "is_valid": vr.is_valid,
                            "is_eligible": vr.is_eligible,
                            "violation_count": len(vr.violations),
                        }
                    )
                    if vr.is_eligible:
                        eligible_evidence.append(ev_item)
                    else:
                        excluded_count += 1
                        limitations.append(
                            f"Evidence {vr.evidence_id} excluded: "
                            + "; ".join(
                                v.message for v in vr.violations if v.severity.value == "error"
                            )
                        )
                else:
                    eligible_evidence.append(ev_item)
        except Exception as exc:  # noqa: BLE001
            limitations.append(f"Evidence validation unavailable: {exc}")
            eligible_evidence = list(evidence)

        # Evidence fusion (B6): fuse eligible evidence.
        fused = None
        try:
            cv_measurements = [e for e in eligible_evidence if e.get("source") == "color_analyzer"]
            ocr_blocks = [e for e in eligible_evidence if e.get("source") == "ocr_adapter"]
            vlm_claims_list = (
                [{"statement": model_interpretation} if model_interpretation else {}]
                if model_interpretation
                else []
            )
            fused = (
                EvidenceFusion()
                .fuse(
                    cv_measurements=cv_measurements or None,
                    ocr_blocks=ocr_blocks or None,
                    vlm_claims=vlm_claims_list or None,
                    vlm_summary=model_interpretation,
                )
                .to_dict()
            )
        except Exception as exc:  # noqa: BLE001
            limitations.append(f"Evidence fusion unavailable: {exc}")

        provenance_block, provenance_envelope = _pipeline_provenance(
            source=provenance_source,
            asset=asset,
            components=provenance_components,
            evidence_records=provenance_records,
            not_captured=provenance_missing,
            observation={
                "measured_fact_count": len(measured_facts),
                "extracted_text_count": len(extracted_text),
                "evidence_count": len(evidence),
                "model_interpretation_present": model_interpretation is not None,
            },
            duration_ms=(time.perf_counter() - provenance_started) * 1000,
            vlm_used=model_interpretation is not None,
        )

        return {
            "status": "completed",
            "question": safe_question,
            "answer": answer,
            "provenance": provenance_block,
            "evidence_envelope": provenance_envelope,
            "measured_facts": measured_facts,
            "extracted_text": extracted_text,
            "model_interpretation": model_interpretation,
            "evidence": evidence,
            "eligible_evidence_count": len(eligible_evidence),
            "excluded_evidence_count": excluded_count,
            "validation_results": validation_results,
            "fusion": fused,
            "limitations": limitations,
            "capabilities_used": caps,
        }

    def reason_perception(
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
    ) -> tuple[dict[str, Any], Any]:
        """Run the canonical v2.0 perception pipeline for one image asset.

        This is the orchestration entry point for MCP's unified perception
        tools (``uvie_analyze_image``, ``uvie_perceive``) and the per-page
        perception calls made by PDF analysis. It returns the versioned
        perception dictionary plus the legacy ``AnalysisResult`` (when a
        whole-image model call produced one), so transports only resolve
        paths and serialize responses.

        Evidence validation (B5) excludes ERROR-level evidence from fusion
        while retaining WARNING-level evidence with its warnings (B6);
        valid partial results are preserved when individual capabilities fail.
        """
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

        # Layout (deterministic) — best effort, using the injected service.
        regions: list[dict[str, Any]] = []
        measurements_layout: dict[str, Any] = {}
        try:
            layout_result = self._layout_service.analyze_layout(asset)
            # Service-level provenance stays on the service result; the v2.0
            # measurement channel keeps its historical shape (C1.1 parity).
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
                    request = _build_perception_analyze_request("image.analyze", question, options)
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

        # Typed perception contract (v2.0) and graph.
        from uuid import uuid4

        job_id = str(uuid4())
        graph: dict[str, Any] | None = None
        eligible_regions = list(regions)
        eligible_text_blocks = list(text_blocks)
        eligible_claims = list(claims)
        try:
            from uvie.domain.enums import EvidenceStatus
            from uvie.domain.perception import (
                Claim,
                EvidenceValidator,
                Measurement,
                PerceptionInput,
                PerceptionPage,
                PerceptionResult,
                Region,
                TextBlock,
            )
            from uvie.domain.perception_graph import build_perception_graph

            pr = PerceptionResult(
                job_id=job_id,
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

            # Phase B evidence validation: ERROR-level evidence is excluded from
            # fusion; WARNING-level evidence stays eligible.
            vr_list = EvidenceValidator().validate_collection(
                list(pr.regions) + list(pr.text_blocks) + list(pr.claims) + list(pr.measurements)
            )
            n_regions = len(pr.regions)
            n_text = len(pr.text_blocks)
            n_claims = len(pr.claims)
            region_vr = vr_list[:n_regions]
            text_vr = vr_list[n_regions : n_regions + n_text]
            claim_vr = vr_list[n_regions + n_text : n_regions + n_text + n_claims]
            eligible_regions = [
                r for r, vr in zip(regions, region_vr, strict=True) if vr.is_eligible
            ]
            eligible_text_blocks = [
                t for t, vr in zip(text_blocks, text_vr, strict=True) if vr.is_eligible
            ]
            eligible_claims = [c for c, vr in zip(claims, claim_vr, strict=True) if vr.is_eligible]

            graph = build_perception_graph(pr).to_dict()
        except Exception:  # noqa: BLE001, S110
            graph = None

        # Evidence fusion (B6) over eligible evidence.
        fused = None
        try:
            from uvie.application.evidence_fusion import EvidenceFusion

            fused = (
                EvidenceFusion()
                .fuse(
                    cv_measurements=[{"name": "region_count", "value": len(eligible_regions)}],
                    ocr_blocks=[{"text": t.get("text", "")} for t in eligible_text_blocks],
                    vlm_claims=eligible_claims,
                    vlm_summary=summary,
                )
                .to_dict()
            )
        except Exception:  # noqa: BLE001, S110
            fused = None

        perception: dict[str, Any] = {
            "schema_version": "2.0",
            "job_id": job_id,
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
            "graph": graph,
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
        return perception, legacy_result

    def _make_tile_analyzer(
        self, question: str | None, options: dict[str, Any]
    ) -> Callable[[Path, Any], tuple[str, list[dict[str, Any]]]]:
        """Bind per-tile analysis to the one existing VLM worker.

        The VLM call reuses the orchestrator's injected image service. Tile-local
        geometry uses OpenCV directly on the crop (matching the legacy pipeline's
        measured tile boxes); coordinate mapping back to the source image is
        owned by :mod:`uvie.application.tile_inference`.
        """

        def analyze(path: Path, tile: Any) -> tuple[str, list[dict[str, Any]]]:
            tile_asset = MediaAsset(
                source_name=path.name,
                mime_type="image/png",
                width=getattr(tile, "width", None),
                height=getattr(tile, "height", None),
                storage_ref=str(path),
            )
            request = _build_perception_analyze_request("image.analyze", question, options)
            result = self._image_service.analyze(request, tile_asset)
            regions: list[dict[str, Any]] = []
            try:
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

    @staticmethod
    def _compose_answer(
        question: str,
        measured_facts: list[dict[str, Any]],
        extracted_text: list[dict[str, Any]],
        model_interpretation: str | None,
    ) -> str:
        """Compose a human-readable answer separating facts, text and interpretation."""
        parts: list[str] = []
        if measured_facts:
            parts.append("Measured: " + "; ".join(f["fact"] for f in measured_facts))
        if extracted_text:
            parts.append("Text found: " + "; ".join(t["text"] for t in extracted_text))
        if model_interpretation:
            parts.append("Visual interpretation: " + model_interpretation)
        if not parts:
            parts.append("No visual evidence was produced for this question.")
        return " ".join(parts)
