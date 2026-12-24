"""Domain model dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

if TYPE_CHECKING:
    from uvie.domain.perception import Provenance

from .enums import CoordinateSpace, MediaType, SourceType, Status, Task


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class BoundingBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    space: CoordinateSpace = CoordinateSpace.PIXEL
    source_width: int | None = None
    source_height: int | None = None


@dataclass(frozen=True)
class MediaAsset:
    asset_id: UUID = field(default_factory=uuid4)
    media_type: MediaType = MediaType.IMAGE
    source_name: str = ""
    mime_type: str = ""
    sha256: str | None = None
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None
    created_at: datetime = field(default_factory=_utc_now)
    storage_ref: str | None = None


@dataclass(frozen=True)
class AnalysisRequest:
    request_id: UUID = field(default_factory=uuid4)
    task: Task = Task.IMAGE_ANALYZE
    asset_ref: UUID = field(default_factory=uuid4)
    question: str | None = None
    options: dict[str, Any] = field(default_factory=dict)
    api_version: str = "v1"
    client_id: str | None = None


@dataclass(frozen=True)
class Finding:
    finding_id: UUID = field(default_factory=uuid4)
    category: str = ""
    label: str = ""
    description: str = ""
    source_type: SourceType = SourceType.VLM
    confidence: float | None = None
    evidence_refs: list[UUID] = field(default_factory=list)
    attributes: dict[str, Any] = field(default_factory=dict)
    parent_evidence_ids: list[str] = field(default_factory=list)

    @property
    def str_id(self) -> str:
        """String representation of finding_id for serialization and cross-referencing."""
        return str(self.finding_id)


@dataclass(frozen=True)
class Evidence:
    evidence_id: UUID = field(default_factory=uuid4)
    kind: str = ""
    asset_ref: UUID = field(default_factory=uuid4)
    coordinates: dict[str, Any] | None = None
    timestamp_ms: int | None = None
    text_excerpt: str | None = None
    method: str | None = None
    limitations: list[str] = field(default_factory=list)
    parent_evidence_ids: list[str] = field(default_factory=list)

    @property
    def str_id(self) -> str:
        """String representation of evidence_id for serialization and cross-referencing."""
        return str(self.evidence_id)


@dataclass(frozen=True)
class ModelMetadata:
    adapter: str = ""
    model_id: str = ""
    runtime: str | None = None
    prompt_version: str | None = None
    timing_ms: dict[str, int] | None = None


@dataclass(frozen=True)
class AnalysisResult:
    request_id: UUID = field(default_factory=uuid4)
    api_version: str = "v1"
    status: Status = Status.COMPLETED
    task: Task = Task.IMAGE_ANALYZE
    summary: str = ""
    findings: list[Finding] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    measurements: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
    model: ModelMetadata | None = None
    timing_ms: dict[str, int] = field(default_factory=dict)
    # C1.4 additive domain provenance; None when not captured.
    provenance: Provenance | None = None


@dataclass(frozen=True)
class ModelObservation:
    """Provider-neutral observation returned by a model adapter."""

    summary: str = ""
    findings: list[Finding] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    measurements: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
    model_id: str = ""
    runtime: str = ""
    prompt_version: str | None = None
    timing_ms: dict[str, int] = field(default_factory=dict)
