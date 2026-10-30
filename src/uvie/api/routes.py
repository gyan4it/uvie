"""FastAPI route definitions for the UVIE REST API.

Routes validate the supplied media path against the configured allowed input
roots, then delegate to the corresponding application service. All business
logic lives in the services; this layer only adapts HTTP requests/responses.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, status

from uvie.adapters.mcp.tools import _map_exception
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import (
    ImageAnalysisService,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.domain.models import AnalysisRequest, MediaAsset, Task
from uvie.media.validator import MediaValidationError
from uvie.security.path_validator import PathSecurityError, resolve_allowed_path

from .schemas import (
    AnalyzeImageRequest,
    AnalyzeLayoutRequest,
    AnalyzeVideoRequest,
    ExtractColorsRequest,
    ReadDocumentRequest,
)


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
    mapped = _map_exception(exc)
    error = mapped["error"]
    code = error["code"]
    status_code = _status_code_for(code)
    detail = ErrorDetail(
        code=code,
        message=error["message"],
        retryable=error["retryable"],
    )
    return HTTPException(
        status_code=status_code,
        detail=detail.model_dump(),
    )


def _status_code_for(code: str) -> int:
    if code == "PATH_NOT_ALLOWED":
        return status.HTTP_403_FORBIDDEN
    if code in ("MEDIA_UNSUPPORTED", "MEDIA_INVALID", "MEDIA_TOO_LARGE"):
        return status.HTTP_422_UNPROCESSABLE_ENTITY
    if code == "MODEL_NOT_CONFIGURED":
        return status.HTTP_400_BAD_REQUEST
    if code == "ADAPTER_UNAVAILABLE":
        return status.HTTP_503_SERVICE_UNAVAILABLE
    if code == "OUTPUT_SCHEMA_INVALID":
        return status.HTTP_422_UNPROCESSABLE_ENTITY
    if code == "TASK_UNSUPPORTED":
        return status.HTTP_400_BAD_REQUEST
    return status.HTTP_500_INTERNAL_SERVER_ERROR


class ErrorDetail:
    """Minimal error detail for HTTP responses."""

    def __init__(self, code: str, message: str, retryable: bool) -> None:
        self.code = code
        self.message = message
        self.retryable = retryable

    def model_dump(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }


def create_router(
    image_service: ImageAnalysisService,
    color_service: ColorAnalysisService,
    document_service: DocumentAnalysisService,
    layout_service: LayoutAnalysisService,
    video_service: VideoAnalysisService,
    allowed_roots: list[str],
) -> APIRouter:
    """Create an APIRouter with all UVIE routes wired to the services."""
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
        except (MediaValidationError, PathSecurityError) as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/colors")
    def extract_colors(request: ExtractColorsRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = color_service.analyze_colors(asset, request.palette_size)
            return {"status": "completed", "result": result}
        except (MediaValidationError, PathSecurityError) as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/document")
    def read_document(request: ReadDocumentRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = document_service.read_document(asset)
            return {"status": "completed", "result": result}
        except (MediaValidationError, PathSecurityError) as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/layout")
    def analyze_layout(request: AnalyzeLayoutRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = layout_service.analyze_layout(asset)
            return {"status": "completed", "result": result}
        except (MediaValidationError, PathSecurityError) as exc:
            raise _handle_error(exc) from exc

    @router.post("/analyze/video")
    def analyze_video(request: AnalyzeVideoRequest) -> dict[str, Any]:
        try:
            asset = _resolve_asset(request.source, allowed_roots)
            result = video_service.analyze_video(
                asset, max_frames=request.max_frames, fps=request.fps
            )
            return result
        except (MediaValidationError, PathSecurityError) as exc:
            raise _handle_error(exc) from exc

    return router
