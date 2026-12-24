"""Versioned perception contract (Phase 2).

This module defines a stable, machine-readable perception schema that
distinguishes measured facts, OCR detections, model inferences, and
cross-validated/contradicted claims. It is additive: legacy
``AnalysisResult`` remains supported.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from .enums import CoordinateSpace, EvidenceRelationType, EvidenceStatus, Status, ValidationSeverity
from .models import BoundingBox, Evidence


@dataclass(frozen=True)
class ConversionResult:
    """Structured result of a conversion operation.

    Captures what was preserved, transformed, omitted, and unavailable
    during a conversion. Does not fabricate missing information.
    """

    success: bool
    source_type: str
    destination_type: str
    preserved_fields: list[str] = field(default_factory=list)
    transformed_fields: list[str] = field(default_factory=list)
    omitted_fields: list[str] = field(default_factory=list)
    unavailable_fields: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    schema_version: str = "1.0.0"


def _utc_now() -> datetime:
    return datetime.now(UTC)


# BBox is an alias for BoundingBox (canonical geometry type).
# Verified: identical fields, types, defaults, and order.
BBox = BoundingBox


@dataclass(frozen=True)
class Provenance:
    engine: str
    method: str
    model_id: str | None = None
    coordinate_space: CoordinateSpace = CoordinateSpace.PIXEL
    source_hash: str | None = None
    timestamp: datetime = field(default_factory=_utc_now)
    preprocessing: list[str] = field(default_factory=list)
    # B2 extension fields:
    model_digest: str | None = None
    adapter: str | None = None
    duration_ms: float | None = None
    parent_evidence_ids: list[str] = field(default_factory=list)
    transformation_history: list[str] = field(default_factory=list)

    @classmethod
    def from_evidence(cls, evidence: Evidence) -> Provenance:
        """Create provenance from an Evidence record.

        Evidence and Provenance are separate concepts:
        - Evidence records WHAT was measured (data, coordinates, text).
        - Provenance records HOW it was measured (engine, method, model).

        Evidence does not carry full lineage (engine, model_id, source_hash).
        Those fields default to "unknown"/None. This is an explicit limitation,
        not a silent fallback. Callers needing full provenance must construct
        Provenance directly.

        Only ``method`` is reliably extracted from Evidence.
        """
        method = evidence.method or "unknown"
        return cls(
            engine="unknown",
            method=method,
            model_id=None,
            coordinate_space=CoordinateSpace.PIXEL,
            source_hash=None,
            preprocessing=[],
            parent_evidence_ids=list(getattr(evidence, "parent_evidence_ids", []) or []),
        )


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
    parent_evidence_ids: list[str] = field(default_factory=list)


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
    parent_evidence_ids: list[str] = field(default_factory=list)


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
    parent_evidence_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Claim:
    claim_id: str = field(default_factory=lambda: str(uuid4()))
    statement: str = ""
    source: str = "model"
    status: EvidenceStatus = EvidenceStatus.MODEL_INFERRED
    confidence: float | None = None
    confidence_basis: str | None = None
    evidence_refs: list[str] = field(default_factory=list)
    attributes: dict[str, Any] = field(default_factory=dict)
    parent_evidence_ids: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EvidenceRelation:
    """Typed relationship between two evidence nodes in a perception graph."""

    relation_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str = ""
    target_id: str = ""
    relation_type: EvidenceRelationType = EvidenceRelationType.SUPPORTS
    confidence: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)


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
    status: Status = Status.COMPLETED
    provenance: Provenance | None = field(
        default_factory=lambda: Provenance(engine="unknown", method="unknown")
    )

    def __post_init__(self) -> None:
        # Coerce string status to Status enum for backward compatibility.
        if isinstance(self.status, Status):
            return
        if isinstance(self.status, str):
            object.__setattr__(self, "status", Status(self.status))
            return
        # Reject unsupported types explicitly.
        raise ValueError(
            f"Unsupported status type: {type(self.status).__name__} (expected Status or str)"
        )

    def to_dict(self) -> Any:
        from datetime import datetime as _dt

        def _convert(obj: Any) -> Any:
            if hasattr(obj, "__dataclass_fields__"):
                return {k: _convert(getattr(obj, k)) for k in obj.__dataclass_fields__}
            if isinstance(obj, (list, tuple, set, frozenset)):
                return [_convert(x) for x in obj]
            if isinstance(obj, dict):
                return {k: _convert(v) for k, v in obj.items()}
            if isinstance(obj, (UUID,)):
                return str(obj)
            if isinstance(obj, _dt):
                return obj.isoformat()
            if isinstance(obj, StrEnum):
                return obj.value
            if hasattr(obj, "value") and not isinstance(obj, str):  # enums
                return obj.value
            return obj

        return _convert(self)


# ---- Evidence validation (B5) ---------------------------------------------


@dataclass(frozen=True)
class ValidationViolation:
    """A single validation violation."""

    rule_id: str
    severity: ValidationSeverity
    message: str
    field: str = ""
    recommendation: str = ""


@dataclass(frozen=True)
class ValidationResult:
    """Result of validating a single evidence item."""

    evidence_id: str
    violations: list[ValidationViolation] = field(default_factory=list)
    is_valid: bool = True
    is_eligible: bool = True


class EvidenceValidator:
    """Deterministic, lightweight evidence validator."""

    def validate(self, evidence: Any) -> ValidationResult:
        """Validate a single evidence item. Does not mutate input."""
        violations: list[ValidationViolation] = []
        eid = (
            getattr(evidence, "str_id", None)
            or getattr(evidence, "evidence_id", None)
            or getattr(evidence, "finding_id", None)
            or getattr(evidence, "claim_id", None)
            or getattr(evidence, "region_id", None)
            or getattr(evidence, "block_id", None)
            or getattr(evidence, "measurement_id", None)
            or ""
        )
        eid = str(eid) if eid else ""

        # Identity rules
        if not eid:
            violations.append(
                ValidationViolation(
                    "EID-001",
                    ValidationSeverity.ERROR,
                    "Missing evidence identifier",
                    "evidence_id",
                )
            )

        # Source attribution
        source = getattr(evidence, "source", None)
        if source is None:
            source = getattr(evidence, "source_type", None)
        if source is None:
            source = getattr(evidence, "method", None)
        if source is None:
            violations.append(
                ValidationViolation("SRC-001", ValidationSeverity.ERROR, "Missing source", "source")
            )
        else:
            src_str = source.value if hasattr(source, "value") else str(source)
            from uvie.domain.enums import SourceType

            known_sources = {s.value for s in SourceType}
            if src_str.lower() not in known_sources:
                violations.append(
                    ValidationViolation(
                        "SRC-002", ValidationSeverity.WARNING, "Unknown source type", "source"
                    )
                )

        # Confidence
        conf = getattr(evidence, "confidence", None)
        if conf is not None:
            if not isinstance(conf, (int, float)):
                violations.append(
                    ValidationViolation(
                        "CONF-001", ValidationSeverity.ERROR, "Non-numeric confidence", "confidence"
                    )
                )
            elif conf != conf:
                violations.append(
                    ValidationViolation(
                        "CONF-001", ValidationSeverity.ERROR, "NaN confidence", "confidence"
                    )
                )
            elif conf < 0.0 or conf > 1.0:
                violations.append(
                    ValidationViolation(
                        "CONF-001",
                        ValidationSeverity.ERROR,
                        "Confidence out of range: " + str(conf),
                        "confidence",
                    )
                )
            elif conf == 1.0:
                src_str = str(source).lower() if source else ""
                if "vlm" in src_str or "model" in src_str:
                    violations.append(
                        ValidationViolation(
                            "CONF-002",
                            ValidationSeverity.WARNING,
                            "Overconfidence for model-inferred claim",
                            "confidence",
                        )
                    )

        # Coordinate / geometry
        bbox = getattr(evidence, "bbox", None)
        if bbox is not None:
            x_min = getattr(bbox, "x_min", None)
            y_min = getattr(bbox, "y_min", None)
            x_max = getattr(bbox, "x_max", None)
            y_max = getattr(bbox, "y_max", None)
            if x_min is not None and y_min is not None and x_max is not None and y_max is not None:
                if x_min > x_max or y_min > y_max:
                    violations.append(
                        ValidationViolation(
                            "COORD-001",
                            ValidationSeverity.ERROR,
                            "Invalid bounding box (min > max)",
                            "bbox",
                        )
                    )
                if x_min < 0 or y_min < 0:
                    violations.append(
                        ValidationViolation(
                            "COORD-001", ValidationSeverity.WARNING, "Negative coordinates", "bbox"
                        )
                    )

        # Provenance
        prov = getattr(evidence, "provenance", None)
        ts = getattr(prov, "timestamp", None) if prov is not None else None
        if ts is not None and isinstance(ts, str):
            from datetime import datetime

            try:
                datetime.fromisoformat(ts)
            except (ValueError, TypeError):
                violations.append(
                    ValidationViolation(
                        "TS-001",
                        ValidationSeverity.ERROR,
                        "Invalid timestamp format",
                        "provenance.timestamp",
                    )
                )

        # Parent references
        parent_ids = getattr(evidence, "parent_evidence_ids", None)
        if parent_ids is not None:
            if eid and eid in parent_ids:
                violations.append(
                    ValidationViolation(
                        "EID-004",
                        ValidationSeverity.ERROR,
                        "Self-parent reference",
                        "parent_evidence_ids",
                    )
                )
            if len(parent_ids) != len(set(parent_ids)):
                violations.append(
                    ValidationViolation(
                        "EID-005",
                        ValidationSeverity.WARNING,
                        "Duplicate parent references",
                        "parent_evidence_ids",
                    )
                )

        # Schema version
        schema = getattr(evidence, "schema_version", None)
        if schema is not None and schema not in ("2.0", "1.0.0", "1.0"):
            violations.append(
                ValidationViolation(
                    "SCHEMA-001",
                    ValidationSeverity.WARNING,
                    "Unsupported schema version: " + str(schema),
                    "schema_version",
                )
            )

        has_error = any(v.severity == ValidationSeverity.ERROR for v in violations)
        is_valid = not has_error
        is_eligible = is_valid

        return ValidationResult(
            evidence_id=eid,
            violations=violations,
            is_valid=is_valid,
            is_eligible=is_eligible,
        )

    def validate_collection(self, items: list[Any]) -> list[ValidationResult]:
        """Validate a collection. Does not mutate input."""
        results = [self.validate(item) for item in items]
        seen: set[str] = set()
        for r in results:
            if r.evidence_id and r.evidence_id in seen:
                r.violations.append(
                    ValidationViolation(
                        "EID-002",
                        ValidationSeverity.ERROR,
                        "Duplicate evidence ID: " + r.evidence_id,
                        "evidence_id",
                    )
                )
                # Rebuild since frozen
            if r.evidence_id:
                seen.add(r.evidence_id)
        # Rebuild results with updated violations
        final: list[ValidationResult] = []
        for r in results:
            has_error = any(v.severity == ValidationSeverity.ERROR for v in r.violations)
            final.append(
                ValidationResult(
                    evidence_id=r.evidence_id,
                    violations=r.violations,
                    is_valid=not has_error,
                    is_eligible=not has_error,
                )
            )
        return final

    def validate_graph(self, graph: Any) -> list[ValidationViolation]:
        """Validate a PerceptionGraph. Returns list of violations."""
        violations: list[ValidationViolation] = []
        nodes = getattr(graph, "nodes", [])
        edges = getattr(graph, "edges", [])
        node_ids = {getattr(n, "node_id", None) for n in nodes}

        for edge in edges:
            src = getattr(edge, "source", "")
            tgt = getattr(edge, "target", "")
            if src and src not in node_ids:
                violations.append(
                    ValidationViolation(
                        "REL-001",
                        ValidationSeverity.ERROR,
                        "Edge source " + repr(src) + " not found in nodes",
                        "source",
                    )
                )
            if tgt and tgt not in node_ids:
                violations.append(
                    ValidationViolation(
                        "REL-001",
                        ValidationSeverity.ERROR,
                        "Edge target " + repr(tgt) + " not found in nodes",
                        "target",
                    )
                )

            rel = getattr(edge, "relation", "")
            rel_str = rel.value if hasattr(rel, "value") else str(rel)
            if (
                rel_str
                and rel_str not in ("",)
                and rel_str
                not in (
                    "contains",
                    "overlaps",
                    "above",
                    "below",
                    "left_of",
                    "right_of",
                    "aligned_left",
                    "aligned_top",
                    "supports",
                    "contradicts",
                    "derived_from",
                    "corroborates",
                    "located_in",
                    "same_as",
                )
            ):
                violations.append(
                    ValidationViolation(
                        "REL-002",
                        ValidationSeverity.WARNING,
                        "Unknown relationship type: " + rel_str,
                        "relation",
                    )
                )

            if src and src == tgt:
                if rel_str == "same_as":
                    violations.append(
                        ValidationViolation(
                            "REL-003", ValidationSeverity.WARNING, "SAME_AS self-link", "relation"
                        )
                    )

        # DERIVED_FROM cycle detection
        derived_edges = [
            (getattr(e, "source", ""), getattr(e, "target", ""))
            for e in edges
            if str(getattr(e, "relation", "")).lower() in ("derived_from", "derived from")
        ]
        adj: dict[str, list[str]] = {}
        for src, tgt in derived_edges:
            adj.setdefault(src, []).append(tgt)
        white, gray, black = 0, 1, 2
        color: dict[str, int] = {}
        for n in node_ids:
            if n:
                color[n] = white

        def dfs(node: str) -> bool:
            color[node] = gray
            for neighbor in adj.get(node, []):
                if neighbor not in color:
                    continue
                if color.get(neighbor, white) == gray:
                    return True
                if color.get(neighbor, white) == white:
                    if dfs(neighbor):
                        return True
            color[node] = black
            return False

        for node in list(color.keys()):
            if color.get(node, white) == white:
                if dfs(node):
                    violations.append(
                        ValidationViolation(
                            "REL-004",
                            ValidationSeverity.ERROR,
                            "Circular DERIVED_FROM relationship detected",
                            "edges",
                        )
                    )
                    break

        return violations
