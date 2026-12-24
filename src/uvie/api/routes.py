"""FastAPI route definitions for the UVIE REST API.

Routes validate the supplied media path against the configured allowed input
roots, then delegate to the corresponding application service. All business
logic lives in the services; this layer only adapts HTTP requests/responses.
"""

from __future__ import annotations

import logging
from typing import Any, cast

from fastapi import APIRouter, HTTPException, status
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError as PydanticValidationError

from uvie.adapters.mcp.tools import _map_exception
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import (
    ImageAnalysisService,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.visual_reasoning_service import VisualReasoningOrchestrator
from uvie.domain.errors import ADAPTER_UNAVAILABLE, INTERNAL_ERROR, UvieError, lookup_error
from uvie.domain.models import AnalysisRequest, MediaAsset, Task
from uvie.security.path_validator import resolve_allowed_path

from .schemas import (
    AnalyzeImageRequest,
    AnalyzeLayoutRequest,
    AnalyzeVideoRequest,
    ErrorDetail,
    ExtractColorsRequest,
    PerceiveRequest,
    ReadDocumentRequest,
    VisualQuestionRequest,
)

logger = logging.getLogger(__name__)

#: Codes produced by the shared MCP exception mapper that are not part of the
#: Phase A domain error registry. Return curated, non-sensitive wording for
#: them; never echo raw exception text or filesystem paths.
_UNREGISTERED_SAFE_ERRORS: dict[str, tuple[str, bool]] = {
    "FILE_NOT_FOUND": ("The requested file was not found.", False),
    "INVALID_ARGUMENT": ("An invalid argument was supplied.", False),
}


def _safe_error(code: str) -> UvieError:
    """Return a curated :class:`UvieError` for an externally visible code."""
    base = lookup_error(code)
    if base.code == code:
        return base
    if code in _UNREGISTERED_SAFE_ERRORS:
        message, retryable = _UNREGISTERED_SAFE_ERRORS[code]
        return UvieError(code=code, message=message, retryable=retryable)
    return INTERNAL_ERROR


def _resolve_asset(source: str, allowed_roots: list[str]) -> MediaAsset:
    resolved = resolve_allowed_path(source, allowed_roots)
    return MediaAsset(
        source_name=resolved.name,
        storage_ref=str(resolved),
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


def _handle_error(exc: BaseException) -> HTTPException:
    """Map an application exception to a safe, structured HTTP error.

    Reuses the shared MCP error-code taxonomy so both transports agree on
    codes, while returning only curated registry messages (never raw exception
    text, filesystem paths, or raw model output). The exception class and code
    are logged for diagnostics without logging sensitive payloads.
    """
    # Pydantic's ValidationError subclasses ValueError, so check it before the
    # shared mapper (which maps generic ValueError to INVALID_ARGUMENT).
    code = (
        "OUTPUT_SCHEMA_INVALID"
        if isinstance(exc, PydanticValidationError)
        else str(_map_exception(exc)["error"]["code"])
    )
    base = _safe_error(code)
    code = base.code
    status_code = _status_code_for(code)
    logger.warning(
        "uvie.rest_error code=%s status=%s exception_type=%s",
        code,
        status_code,
        type(exc).__name__,
    )
    detail = ErrorDetail(
        code=code,
        message=base.message,
        retryable=base.retryable,
    )
    return HTTPException(
        status_code=status_code,
        detail=detail.model_dump(),
    )


def _orchestrator_unavailable() -> HTTPException:
    """Explicit 503 when a test-configured app has no injected orchestrator."""
    base = lookup_error(ADAPTER_UNAVAILABLE.code)
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=ErrorDetail(
            code=base.code,
            message=base.message,
            retryable=base.retryable,
        ).model_dump(),
    )


def _status_code_for(code: str) -> int:
    if code == "PATH_NOT_ALLOWED":
        return status.HTTP_403_FORBIDDEN
    if code in ("FILE_NOT_FOUND", "INPUT_NOT_FOUND"):
        return status.HTTP_404_NOT_FOUND
    if code in ("MEDIA_UNSUPPORTED", "UNSUPPORTED_FORMAT"):
        return status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    if code in (
        "MEDIA_INVALID",
        "MEDIA_TOO_LARGE",
        "MEDIA_LIMIT_EXCEEDED",
        "FILE_TOO_LARGE",
        "INVALID_INPUT",
        "IMAGE_DECODE_FAILED",
        "PDF_PARSE_FAILED",
        "OUTPUT_SCHEMA_INVALID",
    ):
        return status.HTTP_422_UNPROCESSABLE_CONTENT
    if code in ("MODEL_NOT_CONFIGURED", "INVALID_ARGUMENT", "TASK_UNSUPPORTED"):
        return status.HTTP_400_BAD_REQUEST
    if code == "MODEL_TIMEOUT":
        return status.HTTP_504_GATEWAY_TIMEOUT
    if code in ("RATE_LIMITED", "QUOTA_OR_RATE_LIMIT"):
        return status.HTTP_429_TOO_MANY_REQUESTS
    if code in ("ADAPTER_UNAVAILABLE", "MODEL_UNAVAILABLE", "RESOURCE_LIMIT"):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def create_router(
    image_service: ImageAnalysisService,
    color_service: ColorAnalysisService,
    document_service: DocumentAnalysisService,
    layout_service: LayoutAnalysisService,
    video_service: VideoAnalysisService,
    allowed_roots: list[str],
    orchestrator: VisualReasoningOrchestrator | None = None,
) -> APIRouter:
    """Create an APIRouter with all UVIE routes wired to the services.

    ``orchestrator`` is optional only for existing test configurations; the
    default application always injects the canonical orchestrator. The two
    orchestrated endpoints return an explicit 503 when it is absent rather than
    constructing one ad-hoc or silently falling back to a different engine.
    """
    router = APIRouter(prefix="/v1")

    @router.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "healthy", "service": "uvie"}

    @router.post("/analyze/image")
    def analyze_image(request: AnalyzeImageRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            domain_request = AnalysisRequest(
                task=Task.IMAGE_ANALYZE,
                question=request.question,
                options={
                    "detail": request.detail,
                    "include_colors": request.include_colors,
                },
            )
            result = image_service.analyze(domain_request, asset)
            return _result_to_dict(result)
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/colors")
    def extract_colors(request: ExtractColorsRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = color_service.analyze_colors(asset, request.palette_size)
            return {"status": "completed", "result": result}
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/document")
    def read_document(request: ReadDocumentRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = document_service.read_document(asset)
            return {"status": "completed", "result": result}
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/layout")
    def analyze_layout(request: AnalyzeLayoutRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = layout_service.analyze_layout(asset)
            return {"status": "completed", "result": result}
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/video")
    def analyze_video(request: AnalyzeVideoRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = video_service.analyze_video(
                asset, max_frames=request.max_frames, fps=request.fps
            )
            return result
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/perceive")
    def perceive(request: PerceiveRequest) -> dict[str, Any]:
        """Unified v2.0 perception through the canonical orchestrator."""
        if orchestrator is None:
            raise _orchestrator_unavailable()
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            perception, _legacy = orchestrator.reason_perception(asset, request.question)
            return cast(
                dict[str, Any], jsonable_encoder({"status": "completed", "result": perception})
            )
        except Exception as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/visual_question")
    def visual_question(request: VisualQuestionRequest) -> dict[str, Any]:
        """Compound visual reasoning through ``VisualReasoningOrchestrator.reason``."""
        if orchestrator is None:
            raise _orchestrator_unavailable()
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = orchestrator.reason(request.question, asset)
            return cast(dict[str, Any], jsonable_encoder({"status": "completed", "result": result}))
        except Exception as exc:
            raise _handle_error(exc) from exc

    return router
