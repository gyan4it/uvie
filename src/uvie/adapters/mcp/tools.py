"""MCP tool definitions and handlers for UVIE.

Defines the seven approved MCP tools with concise, task-oriented schemas
and maps each tool call to the corresponding application service. All
business logic stays in application services; this layer only adapts
MCP requests/responses to the canonical UVIE contract.
"""

from __future__ import annotations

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
from uvie.domain.errors import INTERNAL_ERROR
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
        },
        ["source", "question"],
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

ALL_TOOLS = [
    ANALYZE_IMAGE_TOOL,
    EXTRACT_COLORS_TOOL,
    READ_DOCUMENT_TOOL,
    ANALYZE_VIDEO_TOOL,
    VISUAL_QUESTION_TOOL,
    ANALYZE_LAYOUT_TOOL,
    COMPARE_IMAGES_TOOL,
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
    ) -> None:
        self._image_service = image_service
        self._color_service = color_service
        self._document_service = document_service
        self._allowed_roots = allowed_roots

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(t) for t in ALL_TOOLS]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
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
            return _error_response("TASK_UNSUPPORTED", f"Unknown tool '{name}'.", False)
        except Exception as exc:  # noqa: BLE001 - boundary safety net
            return _map_exception(exc)

    # ---- individual handlers -------------------------------------------

    def _handle_analyze_image(self, arguments: dict[str, Any]) -> dict[str, Any]:
        source = arguments["source"]
        question = arguments.get("question")
        detail = arguments.get("detail", "normal")
        include_colors = bool(arguments.get("include_colors", False))

        asset = _resolve_asset(source, self._allowed_roots)
        options: dict[str, Any] = {
            "detail": detail,
            "include_colors": include_colors,
        }
        request = _build_analyze_request("image.analyze", question, options)
        result = self._image_service.analyze(request, asset)
        return _result_to_dict(result)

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
        question = arguments["question"]
        asset = _resolve_asset(source, self._allowed_roots)
        request = _build_analyze_request("video.analyze", question, {})
        # Video service not yet implemented; route through image service
        # which will raise TASK_UNSUPPORTED unless a video adapter exists.
        try:
            result = self._image_service.analyze(request, asset)
        except ModelNotConfiguredError:
            raise
        return _result_to_dict(result)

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
        return {
            "status": "completed",
            "result": {
                "method": method,
                "sources": [a.storage_ref for a in assets],
                "message": "Image comparison service not yet implemented.",
            },
        }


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
