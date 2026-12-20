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

#: Default complexity score at or above which a page is considered to contain
#: visual content that native text extraction cannot capture.
VLM_COMPLEXITY_THRESHOLD = 0.45

#: Default fraction of a document's pages that may be sent to the VLM.
VLM_MAX_PAGE_FRACTION = 0.25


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


# ---- Selective VLM routing -------------------------------------------------


def _raster_complexity_signals(storage_ref: str) -> dict[str, float]:
    """Measure cheap, deterministic visual-complexity signals from a raster.

    These signals decide whether a page needs VLM interpretation. They use
    Pillow only (no extra model calls) so the decision is fast and repeatable.
    """
    from PIL import Image, ImageChops, ImageFilter, ImageStat

    with Image.open(storage_ref) as img:
        rgb = img.convert("RGB")
        # Downscale for speed; signals are ratios so scale does not matter.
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
    """Combine page evidence into a 0..1 score for VLM necessity.

    Weighting rationale: embedded image area and colourfulness indicate
    photographs/charts (the main reason to call a VLM); vector drawings
    indicate diagrams; sparse native text means less text evidence to rely on;
    edge density captures dense visual structure.
    """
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
    """Resolve how many pages may be sent to the VLM.

    Guarantees the spec rule "never send every page of a multi-page document
    to the VLM" by capping the budget below the page count.
    """
    import math

    if requested is not None and requested >= 0:
        budget = int(requested)
    else:
        budget = max(1, math.ceil(page_count * VLM_MAX_PAGE_FRACTION))
    if page_count > 1:
        budget = min(budget, page_count - 1)
    return max(0, budget)


def _select_vlm_pages(
    scores: dict[int, float],
    *,
    budget: int,
    question: str | None,
    threshold: float,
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
    ) -> None:
        self._image_service = image_service
        self._color_service = color_service
        self._document_service = document_service
        self._allowed_roots = allowed_roots
        self._video_service = video_service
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
                frame_result = self._image_service.analyze(request, frame_asset)
                timeline.append(
                    {
                        "timestamp_ms": frame.get("timestamp_ms"),
                        "frame_index": index,
                        "observation": frame_result.summary or "",
                        "source": "vlm",
                        "status": "completed",
                    }
                )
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
            measurements_layout = layout_result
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
            color_measurements = {"palette": color_result}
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
        import tempfile
        import time
        import uuid
        from pathlib import Path

        import pymupdf

        source = arguments["source"]
        question = arguments.get("question")
        page_range = arguments.get("page_range")
        max_pages = int(arguments.get("max_pages", 20))
        raster_dpi = int(arguments.get("raster_dpi", 150))
        max_vlm_pages = arguments.get("max_vlm_pages")
        vlm_threshold = float(arguments.get("vlm_threshold", VLM_COMPLEXITY_THRESHOLD))
        max_tiles = int(arguments.get("max_tiles", 8))
        total_timeout_s = float(arguments.get("total_timeout_s", 600.0))
        tile_inference = bool(arguments.get("tile_inference", False))
        started = time.perf_counter()
        # Cooperative deadline shared with tile inference. ``0`` disables it.
        deadline = time.monotonic() + total_timeout_s if total_timeout_s > 0 else None

        # Argument validation (clear error codes instead of silent clamping).
        if max_pages < 1:
            raise ValueError("max_pages must be >= 1")
        if not 36 <= raster_dpi <= 600:
            raise ValueError("raster_dpi must be between 36 and 600")
        if max_tiles < 1:
            raise ValueError("max_tiles must be >= 1")
        if total_timeout_s < 0:
            raise ValueError("total_timeout_s must be >= 0")
        if max_vlm_pages is not None and int(max_vlm_pages) < 0:
            raise ValueError("max_vlm_pages must be >= 0")
        if not 0.0 <= vlm_threshold <= 1.0:
            raise ValueError("vlm_threshold must be within [0, 1]")

        # Resolve + validate path (security preserved).
        resolved = resolve_allowed_path(source, self._allowed_roots)
        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError(f"PDF not found: {resolved}")
        if resolved.suffix.lower() != ".pdf":
            raise ValueError(f"Not a PDF file: {resolved}")

        from uvie.media.pdf_ingestor import PdfIngestor

        ingestor = PdfIngestor()
        try:
            ingested = ingestor.ingest(str(resolved), page_range=page_range)
        except Exception as exc:  # noqa: BLE001
            return _error_response("PDF_PARSE_FAILED", str(exc), True)

        total_pages = ingested.get("page_count", 0)
        selected_pages_all = ingested.get("pages", [])
        pages_info = selected_pages_all[:max_pages]

        temp_dir = Path(tempfile.gettempdir()) / "uvie_pdf_pages" / str(uuid.uuid4())
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_files: list[Path] = []

        scale = raster_dpi / 72.0
        page_results: list[dict[str, Any]] = []
        warnings: list[str] = []
        errors: list[dict[str, Any]] = []
        timed_out = False
        cleaned_files = 0

        if len(selected_pages_all) > max_pages:
            warnings.append(
                f"Page limit applied: processing {max_pages} of "
                f"{len(selected_pages_all)} selected pages."
            )

        # --- Phase 1: deterministic preparation (no VLM) -------------------
        prepared: list[dict[str, Any]] = []
        doc = pymupdf.open(str(resolved))
        try:
            for pinfo in pages_info:
                page_number = int(pinfo["page_number"])
                classification = pinfo.get("page_type", "uncertain")
                native_text = pinfo.get("native_text") or ""
                item: dict[str, Any] = {
                    "pinfo": pinfo,
                    "page_number": page_number,
                    "classification": classification,
                    "native_text": native_text,
                    "native_blocks": [
                        {
                            "block_id": f"pdf-p{page_number}-s{i}",
                            "text": span.get("text", ""),
                            "bbox": span.get("bbox"),
                            "font": span.get("font"),
                            "size": span.get("size"),
                            "source": "pdf_native",
                            "engine": "pymupdf",
                            "confidence": None,
                            "status": "extracted",
                            "coordinate_space": "pdf_points",
                        }
                        for i, span in enumerate(pinfo.get("text_spans") or [])
                    ],
                    "raster": None,
                    "signals": None,
                    "score": 0.0,
                    "raster_error": None,
                }
                if classification in ("scanned", "mixed", "uncertain"):
                    try:
                        page_obj = doc[page_number - 1]
                        pix = page_obj.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
                        img_path = temp_dir / f"page_{page_number}.png"
                        pix.save(str(img_path))
                        temp_files.append(img_path)
                        item["raster"] = img_path
                        item["signals"] = _raster_complexity_signals(str(img_path))
                        item["score"] = _vlm_complexity_score(
                            item["signals"],
                            image_area_ratio=float(pinfo.get("image_area_ratio") or 0.0),
                            drawing_count=int(pinfo.get("drawing_count") or 0),
                            text_length=len(native_text),
                        )
                    except Exception as exc:  # noqa: BLE001
                        item["raster_error"] = str(exc)
                prepared.append(item)
        finally:
            doc.close()

        # --- Phase 2: selective VLM routing --------------------------------
        vlm_budget = _vlm_page_budget(
            len(prepared), int(max_vlm_pages) if max_vlm_pages is not None else None
        )
        scores = {
            item["page_number"]: item["score"] for item in prepared if item["raster"] is not None
        }
        vlm_selection = _select_vlm_pages(
            scores, budget=vlm_budget, question=question, threshold=vlm_threshold
        )
        # A semantic question with no visually complex page still needs visual
        # interpretation: rasterize and send the first page only.
        if question and not vlm_selection and prepared and vlm_budget > 0:
            fallback = prepared[0]
            if fallback["raster"] is None:
                try:
                    doc = pymupdf.open(str(resolved))
                    try:
                        page_obj = doc[fallback["page_number"] - 1]
                        pix = page_obj.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
                        img_path = temp_dir / f"page_{fallback['page_number']}.png"
                        pix.save(str(img_path))
                        temp_files.append(img_path)
                        fallback["raster"] = img_path
                    finally:
                        doc.close()
                except Exception as exc:  # noqa: BLE001
                    fallback["raster_error"] = str(exc)
            if fallback["raster"] is not None:
                vlm_selection[fallback["page_number"]] = (
                    "selected to answer the question (highest-value page)"
                )

        # --- RAM precheck before heavy VLM work -----------------------------
        from uvie.application.resource_gate import check_ram_available

        ram_ok, ram_msg = check_ram_available(min_free_mb=1000)
        if not ram_ok:
            return _error_response("RAM_INSUFFICIENT", ram_msg, True)
        if "CAUTION" in ram_msg:
            warnings.append(ram_msg)

        # --- Phase 3: per-page perception ----------------------------------
        overrun_pages: list[dict[str, Any]] = []
        try:
            for index, item in enumerate(prepared):
                page_start = time.perf_counter()
                remaining_before_ms = (
                    round((deadline - page_start) * 1000, 1) if deadline is not None else None
                )
                page_number = item["page_number"]
                pinfo = item["pinfo"]
                classification = item["classification"]
                page_warnings: list[str] = []
                page_errors: list[str] = []

                page_result: dict[str, Any] = {
                    "page_number": page_number,
                    "width": pinfo.get("width"),
                    "height": pinfo.get("height"),
                    "rotation": pinfo.get("rotation", 0),
                    "classification": classification,
                    "native_text": item["native_text"],
                    "native_text_block_count": len(item["native_blocks"]),
                    "image_count": pinfo.get("image_count", 0),
                    "drawing_count": pinfo.get("drawing_count", 0),
                    "image_area_ratio": pinfo.get("image_area_ratio", 0.0),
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

                if timed_out:
                    page_result["processing_profile"] = "skipped_timeout"
                    page_result["status"] = "skipped"
                    page_result["timing_ms"] = {
                        "page_processing_ms": 0.0,
                        "budget_remaining_before_ms": remaining_before_ms,
                        "crossed_deadline": False,
                        "skipped_before_start": True,
                    }
                    page_warnings.append("Skipped: document time budget exhausted.")
                    page_result["vlm"] = {
                        "policy": "never",
                        "used": False,
                        "reason": "skipped: document time budget exhausted",
                    }
                    page_results.append(page_result)
                    continue

                if classification == "digital" and item["raster"] is None:
                    page_result["processing_profile"] = "native_text_only"
                    page_result["text_blocks"] = item["native_blocks"]
                    page_result["vlm"] = {
                        "policy": "never",
                        "used": False,
                        "reason": "digital page: native text extraction only, no rasterization",
                    }
                elif item["raster_error"]:
                    page_result["processing_profile"] = "page_preparation_failed"
                    page_result["status"] = "failed"
                    page_errors.append(item["raster_error"])
                    page_warnings.append(
                        "Rasterization or complexity analysis failed; page was not "
                        "processed visually."
                    )
                else:
                    use_vlm = page_number in vlm_selection
                    if use_vlm:
                        vlm_reason = vlm_selection[page_number]
                    elif page_number in scores:
                        if scores[page_number] < vlm_threshold:
                            vlm_reason = (
                                f"visual complexity {scores[page_number]:.2f} "
                                f"< threshold {vlm_threshold:.2f}"
                            )
                        else:
                            vlm_reason = (
                                f"VLM budget of {vlm_budget} page(s) exhausted by "
                                f"higher-complexity pages"
                            )
                    else:
                        vlm_reason = "page was not scored for visual complexity"
                    run_ocr = classification in ("scanned", "uncertain")
                    page_result["processing_profile"] = f"{classification}+image_pipeline" + (
                        "+vlm" if use_vlm else ""
                    )
                    try:
                        from PIL import Image as _PILImage

                        with _PILImage.open(item["raster"]) as _im:
                            width, height = _im.size
                        asset = MediaAsset(
                            source_name=item["raster"].name,
                            mime_type="image/png",
                            width=width,
                            height=height,
                            storage_ref=str(item["raster"]),
                        )
                        perception, _legacy = self._run_unified_pipeline(
                            asset,
                            question if use_vlm else None,
                            run_ocr=run_ocr,
                            vlm_policy="auto" if use_vlm else "never",
                            max_tiles=max_tiles,
                            vlm_reason=vlm_reason,
                            tiles=tile_inference and use_vlm,
                            deadline=deadline,
                        )
                        text_blocks = list(perception.get("text_blocks") or [])
                        if classification in ("mixed", "digital"):
                            # Native text is authoritative where available; keep
                            # provenance and avoid double-counting OCR output.
                            text_blocks = item["native_blocks"] + text_blocks
                            perception["text_blocks"] = text_blocks
                        page_result["perception"] = perception
                        page_result["text_blocks"] = text_blocks
                        page_result["vlm"] = perception.get("vlm")
                    except Exception as exc:  # noqa: BLE001
                        page_result["processing_profile"] = f"{classification}+failed"
                        page_result["status"] = "failed"
                        page_errors.append(str(exc))
                        page_warnings.append("Image pipeline failed for page.")

                page_ms = round((time.perf_counter() - page_start) * 1000, 1)
                page_result["timing_ms"] = {
                    "page_processing_ms": page_ms,
                    "budget_remaining_before_ms": remaining_before_ms,
                }
                if remaining_before_ms is not None and page_ms > remaining_before_ms:
                    # This page consumed the remaining budget *and* more: the
                    # overrun is attributable to it, not to the deadline check.
                    page_result["timing_ms"]["crossed_deadline"] = True
                    overrun_pages.append(
                        {
                            "page_number": page_number,
                            "page_processing_ms": page_ms,
                            "budget_remaining_before_ms": remaining_before_ms,
                            "overrun_ms": round(page_ms - remaining_before_ms, 1),
                        }
                    )
                else:
                    page_result["timing_ms"]["crossed_deadline"] = False
                page_results.append(page_result)

                elapsed = time.perf_counter() - started
                if elapsed > total_timeout_s and index < len(prepared) - 1:
                    timed_out = True
                    warnings.append(
                        f"Document time budget of {total_timeout_s:g}s exceeded after "
                        f"page {page_number} "
                        f"(elapsed {elapsed:.2f}s, overrun "
                        f"{(elapsed - total_timeout_s) * 1000:.0f} ms); "
                        f"remaining pages were skipped. The overrun is the tail of "
                        f"an in-flight VLM request that could not be cancelled."
                    )
        finally:
            for temp_file in temp_files:
                try:
                    if temp_file.exists():
                        temp_file.unlink()
                        cleaned_files += 1
                except OSError:
                    pass
            try:
                if temp_dir.exists():
                    temp_dir.rmdir()
            except OSError:
                pass

        # Document-level aggregation.
        page_classifications = {
            "digital": sum(1 for p in page_results if p["classification"] == "digital"),
            "scanned": sum(1 for p in page_results if p["classification"] == "scanned"),
            "mixed": sum(1 for p in page_results if p["classification"] == "mixed"),
            "uncertain": sum(1 for p in page_results if p["classification"] == "uncertain"),
        }
        failed_pages = [p["page_number"] for p in page_results if p.get("errors")]
        skipped_pages = [
            p["page_number"]
            for p in page_results
            if p.get("processing_profile") == "skipped_timeout"
        ]
        errors = [
            {"page_number": p["page_number"], "messages": p["errors"]}
            for p in page_results
            if p.get("errors")
        ]

        if page_results and len(failed_pages) == len(page_results):
            overall = "failed"
        elif failed_pages or skipped_pages:
            overall = "partial"
        else:
            overall = "completed"

        vlm_pages = sorted(
            p["page_number"] for p in page_results if (p.get("vlm") or {}).get("used")
        )
        tiled_pages = sorted(
            p["page_number"]
            for p in page_results
            if ((p.get("vlm") or {}).get("tiles") or {}).get("executed")
        )
        tiles_processed = sum(
            len(((p.get("vlm") or {}).get("tiles") or {}).get("tiles_succeeded") or [])
            for p in page_results
        )
        tiles_failed = sum(
            len(((p.get("vlm") or {}).get("tiles") or {}).get("tiles_failed") or [])
            for p in page_results
        )
        elapsed_s = time.perf_counter() - started

        document_result = {
            "schema_version": "2.0",
            "source": str(resolved),
            "metadata": ingested.get("metadata", {}),
            "page_count": total_pages,
            "selected_pages": ingested.get("selected_pages", []),
            "processed_pages": len(page_results),
            "page_classifications": page_classifications,
            "pages": page_results,
            "overall_status": overall,
            "failed_pages": failed_pages,
            "skipped_pages": skipped_pages,
            "warnings": warnings,
            "errors": errors,
            "vlm_usage": {
                "policy": "selective",
                "threshold": vlm_threshold,
                "budget": vlm_budget,
                "pages_scored": len(scores),
                "pages_with_vlm": vlm_pages,
                "selection": {str(k): v for k, v in sorted(vlm_selection.items())},
                "scores": {str(k): v for k, v in sorted(scores.items())},
            },
            "resource": {
                "sequential": True,
                "max_pages": max_pages,
                "raster_dpi": raster_dpi,
                "max_tiles": max_tiles,
                "tile_inference": tile_inference,
                "tiles_processed": tiles_processed,
                "tiles_failed": tiles_failed,
                "tiled_pages": tiled_pages,
                "total_timeout_s": total_timeout_s,
                "timeout_triggered": timed_out,
                "deadline_exceeded": elapsed_s > total_timeout_s,
                "deadline_overrun_ms": round(max(0.0, elapsed_s - total_timeout_s) * 1000, 1),
                "deadline": {
                    "enabled": deadline is not None,
                    "enforced_at": "page boundary",
                    "overrun_ms": round(max(0.0, elapsed_s - total_timeout_s) * 1000, 1),
                    "overrun_pages": overrun_pages,
                    "cause": (
                        "an in-flight VLM request cannot be interrupted; the "
                        "overrun is the remainder of that request"
                        if overrun_pages
                        else None
                    ),
                },
                "cancellation_supported": False,
                "cancellation": {
                    "supported": False,
                    "simulated": False,
                    # Investigated in adapters/models/ollama_adapter.py:
                    # analyze_image() calls a synchronous
                    # httpx.Client.post("/api/generate", stream=False).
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
                        "(default 180s); that timeout is the upper bound on a "
                        "document run"
                    ),
                    "partial_results_preserved": True,
                },
                "temp_files_created": len(temp_files),
                "temp_files_cleaned": cleaned_files,
            },
            "timing_ms": {"total_ms": round((time.perf_counter() - started) * 1000, 1)},
            "summary": (
                f"Processed {len(page_results)} of {total_pages} pages: "
                f"{page_classifications['digital']} digital, "
                f"{page_classifications['scanned']} scanned, "
                f"{page_classifications['mixed']} mixed, "
                f"{page_classifications['uncertain']} uncertain; "
                f"VLM used on {len(vlm_pages)} page(s)."
            ),
        }
        return {"status": "completed", "result": document_result}


def _tiled_legacy_result(summary: str, tile_info: dict[str, Any]) -> Any:
    """Build a legacy ``AnalysisResult`` from aggregated tile evidence.

    Used only when tile inference replaces the whole-image VLM call, so the
    legacy ``uvie_analyze_image`` keys stay populated without a second model
    pass over the full image.
    """
    from uvie.domain.models import AnalysisResult, ModelMetadata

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
    )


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
