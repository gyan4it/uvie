"""Pydantic schemas for the REST API request/response boundary.

These schemas are HTTP-friendly: they accept local file paths and optional
tuning parameters, and return plain JSON-serializable results. The route
handlers translate between these and the domain models/services.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeImageRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image file to analyze.")
    question: str | None = Field(None, description="Natural-language question about the image.")
    detail: str = Field("normal", description="Analysis detail level: 'normal' or 'high'.")
    include_colors: bool = Field(
        False, description="Also return deterministic colour measurements."
    )


class ExtractColorsRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image file.")
    palette_size: int = Field(
        8, ge=1, le=64, description="Number of colours in the palette (1-64)."
    )


class ReadDocumentRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image or document file.")


class AnalyzeLayoutRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image file.")


class AnalyzeVideoRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the video file.")
    max_frames: int = Field(12, ge=1, le=120, description="Maximum number of frames to sample.")
    fps: float = Field(1.0, gt=0, description="Requested sampling rate in frames per second.")


class PerceiveRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image file to perceive.")
    question: str | None = Field(
        None, description="Optional natural-language question guiding perception."
    )


class VisualQuestionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str = Field(description="Local path to the image or video file.")
    question: str = Field(
        ..., min_length=1, description="Non-empty natural-language question about the asset."
    )


class ErrorDetail(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    code: str = Field(description="Stable UVIE error code.")
    message: str = Field(description="Human-readable safe message.")
    retryable: bool = Field(description="Whether the request may be retried.")


class ApiErrorResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: str = Field("error")
    error: ErrorDetail


# Response shapes are intentionally plain dicts so callers can evolve the
# payload without breaking the schema contract; the "status" field signals
# success or failure.
AnalyzeImageResponse = dict[str, Any]
ExtractColorsResponse = dict[str, Any]
ReadDocumentResponse = dict[str, Any]
AnalyzeLayoutResponse = dict[str, Any]
AnalyzeVideoResponse = dict[str, Any]
PerceiveResponse = dict[str, Any]
VisualQuestionResponse = dict[str, Any]
HealthResponse = dict[str, Any]
