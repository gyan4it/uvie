"""Versioned evidence envelope â€” unified contract across UVIE and LiGeo.

This module defines the canonical evidence envelope that bridges UVIE's
existing evidence types (FusedEvidence, InferenceResult, AnalysisResult,
Evidence) with LiGeo-Perception's VIR schema. It is an *additive* contract:
existing UVIE API/CLI/MCP schemas are preserved; this envelope is used for
cross-subsystem evidence exchange and provenance tracking.

Design rules (from UNIFIED_AGENTS.md):
- DETECTED and DERIVED evidence must preserve raw measurement and derivation
  references.
- INTERPRETED claims remain unverified unless corroborated or reviewed.
- ENVIRONMENT results describe capability availability, not document content.
- Confidence is not comparable across sensors unless calibrated.
- Preserve the original subsystem payload; do not flatten away provenance.
- Use adapters and versioned migrations; do not break existing contracts.

Schema version: 1.0.0
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class EvidenceTier(StrEnum):
    """Evidence tier â€” must not be treated as interchangeable."""

    DETECTED = "DETECTED"
    DERIVED = "DERIVED"
    INTERPRETED = "INTERPRETED"
    ENVIRONMENT = "ENVIRONMENT"


class VerificationStatus(StrEnum):
    """Verification state of an evidence item."""

    UNVERIFIED = "UNVERIFIED"
    CORROBORATED = "CORROBORATED"
    HUMAN_REVIEWED = "HUMAN_REVIEWED"
    REJECTED = "REJECTED"


class SourceSubsystem(StrEnum):
    """Subsystem that produced the evidence."""

    UVIE = "uvie"
    LIGEO = "ligeo"
    OLLAMA_VLM = "ollama_vlm"
    HUMAN = "human"


class EvidenceKind(StrEnum):
    """Kind of evidence observation."""

    GEOMETRY = "geometry"
    PIXEL = "pixel"
    OCR = "ocr"
    PDF_TEXT = "pdf_text"
    SEMANTIC_CLAIM = "semantic_claim"
    AVAILABILITY = "availability"
    COLOR = "color"
    CONTRAST = "contrast"
    EDGE = "edge"
    REGION = "region"
    DIAGRAM = "diagram"
    DOCUMENT = "document"
    PRINT_BLEED = "print_bleed"
    SIMILARITY = "similarity"
    REGISTRATION = "registration"
    VISUAL_REGRESSION = "visual_regression"
    APAI_ASSESSMENT = "apai_assessment"
    OTHER = "other"


class Confidence(BaseModel):
    """Confidence descriptor â€” not comparable across sensors unless calibrated."""

    value: float | None = Field(
        None, ge=0.0, le=1.0, description="0-1 confidence band, or null if not provided"
    )
    meaning: str = Field(
        "source-defined-or-not-provided",
        description="How the value should be interpreted",
    )


class Verification(BaseModel):
    """Verification state and references."""

    status: VerificationStatus = VerificationStatus.UNVERIFIED
    references: list[str] = Field(default_factory=list)


class Timing(BaseModel):
    """Timing information."""

    duration_ms: float | None = None


class Source(BaseModel):
    """Provenance of the evidence."""

    subsystem: SourceSubsystem
    version: str = Field(..., description="Package version of the producing subsystem")
    component: str = Field(..., description="Sensor or adapter name")
    request_id: str | None = None


class PageRef(BaseModel):
    """Page/asset reference."""

    page_number: int | None = None
    width: int | None = None
    height: int | None = None
    asset_id: str | None = None


class ProvenanceRecord(BaseModel):
    """Typed provenance for cross-subsystem evidence exchange.

    Derived from domain Provenance. Domain Provenance remains authoritative.
    This is the typed replacement for the untyped provenance dict field.
    """

    engine: str = "unknown"
    method: str = "unknown"
    model_id: str | None = None
    model_digest: str | None = None
    adapter: str | None = None
    coordinate_space: str = "pixel"
    source_hash: str | None = None
    timestamp: str | None = None
    duration_ms: float | None = None
    preprocessing: list[str] = Field(default_factory=list)
    parent_evidence_ids: list[str] = Field(default_factory=list)
    transformation_history: list[str] = Field(default_factory=list)

    @classmethod
    def from_domain_provenance(cls, prov: Any) -> ProvenanceRecord:
        """Create from a domain Provenance dataclass."""
        ts = getattr(prov, "timestamp", None)
        if hasattr(ts, "isoformat"):
            ts_str = ts.isoformat()  # type: ignore[union-attr]
        else:
            ts_str = str(ts) if ts else None
        cs = getattr(prov, "coordinate_space", None)
        if hasattr(cs, "value"):
            cs_str = cs.value  # type: ignore[union-attr]
        else:
            cs_str = str(cs) if cs else "pixel"
        return cls(
            engine=getattr(prov, "engine", "unknown") or "unknown",
            method=getattr(prov, "method", "unknown") or "unknown",
            model_id=getattr(prov, "model_id", None),
            model_digest=getattr(prov, "model_digest", None),
            adapter=getattr(prov, "adapter", None),
            coordinate_space=cs_str,
            source_hash=getattr(prov, "source_hash", None),
            timestamp=ts_str,
            duration_ms=getattr(prov, "duration_ms", None),
            preprocessing=list(getattr(prov, "preprocessing", []) or []),
            parent_evidence_ids=list(getattr(prov, "parent_evidence_ids", []) or []),
            transformation_history=list(getattr(prov, "transformation_history", []) or []),
        )

    def to_domain_provenance(self) -> Any:
        """Convert to domain Provenance dataclass."""
        from uvie.domain.enums import CoordinateSpace
        from uvie.domain.perception import Provenance

        try:
            cs = CoordinateSpace(self.coordinate_space)
        except ValueError:
            cs = CoordinateSpace.PIXEL
        ts = None
        if self.timestamp:
            from datetime import datetime

            try:
                ts = datetime.fromisoformat(self.timestamp)
            except (ValueError, TypeError):
                ts = None
        if ts is None:
            from datetime import UTC
            from datetime import datetime as dt

            ts = dt.now(UTC)
        return Provenance(
            engine=self.engine,
            method=self.method,
            model_id=self.model_id,
            coordinate_space=cs,
            source_hash=self.source_hash,
            timestamp=ts,
            preprocessing=list(self.preprocessing),
            model_digest=self.model_digest,
            adapter=self.adapter,
            duration_ms=self.duration_ms,
            parent_evidence_ids=list(self.parent_evidence_ids),
            transformation_history=list(self.transformation_history),
        )


class EvidenceEnvelope(BaseModel):
    """Canonical versioned evidence envelope.

    Bridges UVIE's existing evidence types (FusedEvidence, InferenceResult,
    AnalysisResult, Evidence) with LiGeo-Perception's VIR schema. Additive:
    existing UVIE API/CLI/MCP schemas are preserved; this envelope is used
    for cross-subsystem evidence exchange and provenance tracking.
    """

    schema_version: str = Field(
        "1.0.0", description="Contract version; consumers must refuse unknown majors"
    )
    evidence_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    asset_id: str | None = None
    page_ref: PageRef | None = None
    source: Source
    tier: EvidenceTier
    kind: EvidenceKind = EvidenceKind.OTHER
    observation: dict[str, Any] = Field(default_factory=dict)
    confidence: Confidence = Field(default_factory=Confidence)
    verification: Verification = Field(default_factory=Verification)
    timing: Timing = Field(default_factory=Timing)
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    provenance: dict[str, Any] = Field(default_factory=dict)
    provenance_record: ProvenanceRecord | None = None
    limitations: list[str] = Field(default_factory=list)
    raw_subsystem_payload: dict[str, Any] | None = Field(
        None, description="Original subsystem payload, preserved for provenance"
    )

    model_config = {"extra": "ignore"}

    @classmethod
    def from_uvie_evidence(
        cls,
        *,
        subsystem_version: str,
        component: str,
        tier: EvidenceTier,
        kind: EvidenceKind,
        observation: dict[str, Any],
        asset_id: str | None = None,
        page_ref: PageRef | None = None,
        request_id: str | None = None,
        confidence_value: float | None = None,
        confidence_meaning: str = "source-defined-or-not-provided",
        verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
        verification_references: list[str] | None = None,
        duration_ms: float | None = None,
        provenance: dict[str, Any] | None = None,
        limitations: list[str] | None = None,
        raw_payload: dict[str, Any] | None = None,
    ) -> EvidenceEnvelope:
        """Create an envelope from a UVIE evidence item."""
        return cls(
            source=Source(
                subsystem=SourceSubsystem.UVIE,
                version=subsystem_version,
                component=component,
                request_id=request_id,
            ),
            tier=tier,
            kind=kind,
            observation=observation,
            asset_id=asset_id,
            page_ref=page_ref,
            confidence=Confidence(value=confidence_value, meaning=confidence_meaning),
            verification=Verification(
                status=verification_status, references=verification_references or []
            ),
            timing=Timing(duration_ms=duration_ms),
            provenance=provenance or {},
            limitations=limitations or [],
            raw_subsystem_payload=raw_payload,
        )

    @classmethod
    def from_ligeo_issue(
        cls,
        *,
        ligeo_version: str,
        component: str,
        issue: dict[str, Any],
        asset_id: str | None = None,
        page_ref: PageRef | None = None,
        request_id: str | None = None,
        provenance: dict[str, Any] | None = None,
    ) -> EvidenceEnvelope:
        """Create an envelope from a LiGeo issue/finding."""
        conf = issue.get("conf")
        try:
            conf_val = float(conf) if conf is not None else None
        except (TypeError, ValueError):
            conf_val = None
        return cls(
            source=Source(
                subsystem=SourceSubsystem.LIGEO,
                version=ligeo_version,
                component=component,
                request_id=request_id,
            ),
            tier=EvidenceTier.DETECTED,
            kind=EvidenceKind.GEOMETRY,
            observation={
                "code": issue.get("t"),
                "detail": issue.get("det"),
                "rect": issue.get("rect"),
            },
            asset_id=asset_id,
            page_ref=page_ref,
            confidence=Confidence(value=conf_val, meaning="measurement-implies-claim band"),
            verification=Verification(status=VerificationStatus.UNVERIFIED),
            provenance=provenance or {},
            limitations=[],
            raw_subsystem_payload=issue,
        )

    @classmethod
    def from_ligeo_vir(
        cls,
        *,
        ligeo_version: str,
        vir: dict[str, Any],
        request_id: str | None = None,
    ) -> list[EvidenceEnvelope]:
        """Create envelopes from a LiGeo VIR document (one per evidence source)."""
        envelopes = []
        asset_id = vir.get("asset_id")
        built_at = vir.get("built_at")
        tier_map = {
            "renderer": EvidenceTier.DETECTED,
            "bitmap": EvidenceTier.DETECTED,
            "pixels": EvidenceTier.DETECTED,
            "ocr": EvidenceTier.DETECTED,
            "vision": EvidenceTier.INTERPRETED,
            "color": EvidenceTier.DETECTED,
            "quality": EvidenceTier.DETECTED,
            "edge": EvidenceTier.DETECTED,
            "geometry": EvidenceTier.DETECTED,
            "similarity": EvidenceTier.DERIVED,
            "registration": EvidenceTier.DERIVED,
            "region": EvidenceTier.DETECTED,
            "document": EvidenceTier.DETECTED,
            "diagram": EvidenceTier.DETECTED,
            "illustration": EvidenceTier.DETECTED,
            "pdf": EvidenceTier.DETECTED,
        }
        kind_map = {
            "renderer": EvidenceKind.GEOMETRY,
            "bitmap": EvidenceKind.PIXEL,
            "pixels": EvidenceKind.PIXEL,
            "ocr": EvidenceKind.OCR,
            "vision": EvidenceKind.SEMANTIC_CLAIM,
            "color": EvidenceKind.COLOR,
            "quality": EvidenceKind.PIXEL,
            "edge": EvidenceKind.EDGE,
            "geometry": EvidenceKind.GEOMETRY,
            "similarity": EvidenceKind.SIMILARITY,
            "registration": EvidenceKind.REGISTRATION,
            "region": EvidenceKind.REGION,
            "document": EvidenceKind.DOCUMENT,
            "diagram": EvidenceKind.DIAGRAM,
            "illustration": EvidenceKind.DIAGRAM,
            "pdf": EvidenceKind.PDF_TEXT,
        }
        for source_key, tier in tier_map.items():
            data = vir.get(source_key)
            if not data:
                continue
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.LIGEO,
                        version=ligeo_version,
                        component=f"vir_builder/{source_key}",
                        request_id=request_id,
                    ),
                    tier=tier,
                    kind=kind_map.get(source_key, EvidenceKind.OTHER),
                    observation=data if isinstance(data, dict) else {"data": data},
                    asset_id=asset_id,
                    timestamp=built_at or datetime.now(UTC).isoformat(),
                    provenance={
                        "input_type": vir.get("input_type"),
                        "vir_schema": vir.get("schema_version"),
                    },
                    limitations=vir.get("limitations", []),
                    raw_subsystem_payload=data if isinstance(data, dict) else None,
                )
            )
        return envelopes

    @classmethod
    def from_uvie_inference_result(
        cls,
        *,
        uvie_version: str,
        result: Any,
        asset_id: str | None = None,
        page_ref: PageRef | None = None,
        request_id: str | None = None,
    ) -> list[EvidenceEnvelope]:
        """Create envelopes from a UVIE InferenceResult."""
        envelopes = []
        for claim in getattr(result, "claims", []) or []:
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.UVIE,
                        version=uvie_version,
                        component="virl/ClaimExtractor",
                        request_id=str(request_id or getattr(result, "request_id", None))
                        if (request_id or getattr(result, "request_id", None))
                        else None,
                    ),
                    tier=EvidenceTier.INTERPRETED,
                    kind=EvidenceKind.SEMANTIC_CLAIM,
                    observation={"claim": claim, "summary": getattr(result, "summary", "")},
                    asset_id=asset_id,
                    page_ref=page_ref,
                    confidence=Confidence(value=None, meaning="model-inferred, unverified"),
                    verification=Verification(status=VerificationStatus.UNVERIFIED),
                    timing=Timing(duration_ms=getattr(result, "duration_ms", None)),
                    provenance={
                        "model_id": getattr(result, "model_id", None),
                        "prompt_version": getattr(result, "prompt_version", None),
                        "outcome": str(getattr(result, "outcome", "")),
                    },
                    limitations=getattr(result, "limitations", []),
                )
            )
        if not envelopes and getattr(result, "response_present", False):
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.UVIE,
                        version=uvie_version,
                        component="virl/ClaimExtractor",
                        request_id=str(request_id or getattr(result, "request_id", None))
                        if (request_id or getattr(result, "request_id", None))
                        else None,
                    ),
                    tier=EvidenceTier.INTERPRETED,
                    kind=EvidenceKind.SEMANTIC_CLAIM,
                    observation={"summary": getattr(result, "summary", "")},
                    asset_id=asset_id,
                    page_ref=page_ref,
                    confidence=Confidence(value=None, meaning="model-inferred, unverified"),
                    verification=Verification(status=VerificationStatus.UNVERIFIED),
                    timing=Timing(duration_ms=getattr(result, "duration_ms", None)),
                    provenance={
                        "model_id": getattr(result, "model_id", None),
                        "outcome": str(getattr(result, "outcome", "")),
                    },
                    limitations=getattr(result, "limitations", []),
                )
            )
        return envelopes

    @classmethod
    def from_uvie_analysis_result(
        cls,
        *,
        uvie_version: str,
        result: Any,
        asset_id: str | None = None,
        page_ref: PageRef | None = None,
        request_id: str | None = None,
    ) -> list[EvidenceEnvelope]:
        """Create envelopes from a UVIE AnalysisResult."""
        envelopes = []
        measurements = getattr(result, "measurements", None) or {}
        if measurements:
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.UVIE,
                        version=uvie_version,
                        component="image_analysis_service",
                        request_id=str(request_id or getattr(result, "request_id", None))
                        if (request_id or getattr(result, "request_id", None))
                        else None,
                    ),
                    tier=EvidenceTier.DETECTED,
                    kind=EvidenceKind.PIXEL,
                    observation={"measurements": measurements},
                    asset_id=asset_id,
                    page_ref=page_ref,
                    confidence=Confidence(value=None, meaning="deterministic measurement"),
                    verification=Verification(status=VerificationStatus.UNVERIFIED),
                    timing=Timing(duration_ms=None),
                    provenance={"task": getattr(result, "task", None)},
                    limitations=getattr(result, "limitations", []),
                )
            )
        for finding in getattr(result, "findings", []) or []:
            source_type = str(getattr(finding, "source_type", "cv")).lower()
            if source_type == "vlm":
                tier = EvidenceTier.INTERPRETED
            elif source_type in ("cv", "ocr", "metadata"):
                tier = EvidenceTier.DETECTED
            else:
                tier = EvidenceTier.DERIVED
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.UVIE,
                        version=uvie_version,
                        component="image_analysis_service",
                        request_id=str(request_id or getattr(result, "request_id", None))
                        if (request_id or getattr(result, "request_id", None))
                        else None,
                    ),
                    tier=tier,
                    kind=EvidenceKind.SEMANTIC_CLAIM
                    if tier == EvidenceTier.INTERPRETED
                    else EvidenceKind.OTHER,
                    observation={
                        "finding": finding
                        if isinstance(finding, dict)
                        else getattr(finding, "__dict__", str(finding))
                    },
                    asset_id=asset_id,
                    page_ref=page_ref,
                    confidence=Confidence(value=getattr(finding, "confidence", None)),
                    verification=Verification(status=VerificationStatus.UNVERIFIED),
                    limitations=getattr(result, "limitations", []),
                )
            )
        for ev in getattr(result, "evidence", []) or []:
            envelopes.append(
                cls(
                    source=Source(
                        subsystem=SourceSubsystem.UVIE,
                        version=uvie_version,
                        component="image_analysis_service",
                        request_id=str(request_id or getattr(result, "request_id", None))
                        if (request_id or getattr(result, "request_id", None))
                        else None,
                    ),
                    tier=EvidenceTier.DETECTED,
                    kind=EvidenceKind.OTHER,
                    observation={
                        "evidence": ev if isinstance(ev, dict) else getattr(ev, "__dict__", str(ev))
                    },
                    asset_id=asset_id,
                    page_ref=page_ref,
                    verification=Verification(status=VerificationStatus.UNVERIFIED),
                    limitations=getattr(result, "limitations", []),
                )
            )
        return envelopes

    def to_vir(self) -> dict[str, Any]:
        """Export as a LiGeo-compatible VIR subset (for cross-subsystem exchange)."""
        return {
            "schema_version": self.schema_version,
            "asset_id": self.asset_id,
            "source_subsystem": self.source.subsystem.value,
            "source_version": self.source.version,
            "component": self.source.component,
            "evidence_tier": self.tier.value,
            "kind": self.kind.value,
            "observation": self.observation,
            "confidence": self.confidence.model_dump(),
            "verification": self.verification.model_dump(),
            "timing": self.timing.model_dump(),
            "timestamp": self.timestamp,
            "provenance": self.provenance,
            "limitations": self.limitations,
        }
