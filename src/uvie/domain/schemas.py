"""Pydantic boundary schemas for the canonical UVIE API contract.

These schemas define the versioned request/response/error shapes exchanged
across MCP, REST and the Python SDK. They are independent of any model SDK.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class MediaInput(BaseModel):
    type: str = Field(..., description="Input source type, e.g. 'local_path'.")
    value: str = Field(..., description="Source identifier or path.")


class Options(BaseModel):
    detail: str = Field("normal", description="Analysis detail level.")
    include_ocr: bool = Field(False, description="Include OCR output.")
    include_layout: bool = Field(False, description="Include layout output.")
    include_colors: bool = Field(False, description="Include colour measurements.")
    palette_size: int = Field(8, description="Colour palette size.", ge=1, le=64)


class AnalyzeRequest(BaseModel):
    api_version: str = Field("v1", description="API version.")
    task: str = Field(..., description="Task name, e.g. 'image.analyze'.")
    input: MediaInput = Field(..., description="Media input source.")
    question: str | None = Field(None, description="Natural-language question.")
    options: Options = Options()


class FindingOut(BaseModel):
    finding_id: UUID
    category: str
    label: str
    description: str
    source_type: str
    confidence: float | None = None
    evidence_refs: list[UUID] = []
    attributes: dict[str, Any] = {}


class EvidenceOut(BaseModel):
    evidence_id: UUID
    kind: str
    asset_ref: UUID
    coordinates: dict[str, Any] | None = None
    timestamp_ms: int | None = None
    text_excerpt: str | None = None
    method: str | None = None
    limitations: list[str] = []


class ModelOut(BaseModel):
    adapter: str
    model_id: str
    runtime: str | None = None
    prompt_version: str | None = None
    timing_ms: dict[str, int] | None = None


class AnalyzeResponse(BaseModel):
    request_id: UUID
    api_version: str = "v1"
    status: str
    task: str
    summary: str
    findings: list[FindingOut] = []
    evidence: list[EvidenceOut] = []
    measurements: dict[str, Any] = {}
    limitations: list[str] = []
    model: ModelOut | None = None
    timing_ms: dict[str, int] = {}


class ErrorDetail(BaseModel):
    code: str
    message: str
    retryable: bool


class ErrorResponse(BaseModel):
    request_id: UUID
    status: str = "error"
    error: ErrorDetail


class ModelOutput(BaseModel):
    """Structured output expected from a VLM adapter (Phase 7)."""

    summary: str = ""
    findings: list[str] = Field(default_factory=list)
    measurements: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)

    model_config = {"extra": "ignore"}
