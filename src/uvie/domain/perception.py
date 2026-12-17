"""Versioned perception contract (Phase 2).

This module defines a stable, machine-readable perception schema that
distinguishes measured facts, OCR detections, model inferences, and
cross-validated/contradicted claims. It is additive: legacy
``AnalysisResult`` remains supported.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from .enums import CoordinateSpace, EvidenceStatus


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class BBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    space: CoordinateSpace = CoordinateSpace.PIXEL
    source_width: int | None = None
    source_height: int | None = None


@dataclass(frozen=True)
class Provenance:
    engine: str
    method: str
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    preprocessing: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Region:
    region_id: str = field(default_factory=lambda: str(uuid4()))
    region_type: str = "region"
    bbox: BBox | None = None
    area: int | None = None
    source: str = "cv"
    method: str = ""
    status: EvidenceStatus = EvidenceStatus.MEASURED
    confidence: float | None = None
    confidence_basis: str | None = None
    evidence_refs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class TextBlock:
    block_id: str = field(default_factory=lambda: str(uuid4()))
    text: str = ""
    bbox: BBox | None = None
    reading_order: int | None = None
    source: str = "ocr"
    engine: str = ""
    confidence: float | None = None
    confidence_basis: str | None = None
    status: EvidenceStatus = EvidenceStatus.OCR_DETECTED


@dataclass(frozen=True)
class Measurement:
    measurement_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = ""
    value: Any = None
    unit: str | None = None
    bbox: BBox | None = None
    method: str = ""
    source: str = "cv"
    status: EvidenceStatus = EvidenceStatus.MEASURED


@dataclass(frozen=True)
class Claim:
    claim_id: str = field(default_factory=lambda: str(uuid4()))
    statement: str = ""
    source: str = "model"
    status: EvidenceStatus = EvidenceStatus.MODEL_INFERRED
    confidence: float | None = None
    confidence_basis: str | None = None
    evidence_refs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Issue:
    issue_id: str = field(default_factory=lambda: str(uuid4()))
    code: str = ""
    message: str = ""
    severity: str = "info"
    stage: str = ""


@dataclass(frozen=True)
class EngineInfo:
    name: str = ""
    version: str | None = None
    status: str = "unknown"


@dataclass(frozen=True)
class PerceptionInput:
    name: str = ""
    input_type: str = "image"
    sha256: str | None = None


@dataclass(frozen=True)
class PerceptionPage:
    page_number: int = 1
    width: int | None = None
    height: int | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL


@dataclass(frozen=True)
class PerceptionResult:
    schema_version: str = "2.0"
    job_id: str = field(default_factory=lambda: str(uuid4()))
    input: PerceptionInput = field(default_factory=PerceptionInput)
    page: PerceptionPage = field(default_factory=PerceptionPage)
    regions: list[Region] = field(default_factory=list)
    text_blocks: list[TextBlock] = field(default_factory=list)
    objects: list[dict[str, Any]] = field(default_factory=list)
    measurements: list[Measurement] = field(default_factory=list)
    relationships: list[dict[str, Any]] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    engines: list[EngineInfo] = field(default_factory=list)
    status: str = "completed"
    provenance: Provenance | None = field(
        default_factory=lambda: Provenance(engine="unknown", method="unknown")
    )

    def to_dict(self) -> Any:
        def _convert(obj: Any) -> Any:
            if hasattr(obj, "__dataclass_fields__"):
                return {k: _convert(getattr(obj, k)) for k in obj.__dataclass_fields__}
            if isinstance(obj, list):
                return [_convert(x) for x in obj]
            if isinstance(obj, dict):
                return {k: _convert(v) for k, v in obj.items()}
            if isinstance(obj, (UUID,)):
                return str(obj)
            if hasattr(obj, "value"):  # enums
                return obj.value
            return obj

        return _convert(self)
