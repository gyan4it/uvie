"""Adapter from legacy AnalysisResult to the versioned perception contract."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

from uvie.domain.enums import CoordinateSpace, EvidenceStatus, SourceType, Status
from uvie.domain.models import AnalysisResult, Evidence, Finding, MediaAsset
from uvie.domain.perception import (
    BBox,
    Claim,
    ConversionResult,
    EngineInfo,
    Issue,
    Measurement,
    PerceptionInput,
    PerceptionPage,
    PerceptionResult,
    Provenance,
    Region,
    TextBlock,
)


def to_perception_result(
    legacy: AnalysisResult,
    asset: MediaAsset,
    *,
    job_id: str | None = None,
    engine_name: str = "uvie",
    method: str = "legacy_adapter",
) -> PerceptionResult:
    """Convert a legacy AnalysisResult into a PerceptionResult (schema 2.0)."""
    regions: list[Region] = []
    for f in legacy.findings:
        source_type = _normalize_source_type(f.source_type)
        status = _SOURCE_TO_STATUS.get(source_type, EvidenceStatus.UNVERIFIED)
        regions.append(
            Region(
                region_id=str(f.finding_id),
                region_type=f.category or "finding",
                source=str(f.source_type.value)
                if hasattr(f.source_type, "value")
                else str(f.source_type),
                method=f.label,
                status=status,
                confidence=f.confidence,
                evidence_refs=[str(r) for r in f.evidence_refs],
            )
        )

    text_blocks: list[TextBlock] = []
    for ev in legacy.evidence:
        if ev.text_excerpt:
            text_blocks.append(
                TextBlock(
                    block_id=str(ev.evidence_id),
                    text=ev.text_excerpt,
                    source="ocr" if ev.method and "ocr" in ev.method.lower() else "legacy",
                    engine=ev.method or "",
                    confidence=None,
                    status=EvidenceStatus.OCR_DETECTED
                    if ev.method and "ocr" in ev.method.lower()
                    else EvidenceStatus.UNVERIFIED,
                )
            )

    measurements: list[Measurement] = []
    for key, value in (legacy.measurements or {}).items():
        measurements.append(
            Measurement(
                name=key,
                value=value,
                source="legacy",
                method="legacy_measurement",
                status=EvidenceStatus.UNVERIFIED,
            )
        )

    claims: list[Claim] = []
    if legacy.summary:
        claims.append(
            Claim(
                statement=legacy.summary,
                source="model",
                status=EvidenceStatus.MODEL_INFERRED,
            )
        )

    issues: list[Issue] = [
        Issue(code="LEGACY", message=lim, severity="info", stage="adapter")
        for lim in legacy.limitations
    ]

    engines: list[EngineInfo] = []
    if legacy.model:
        engines.append(
            EngineInfo(
                name=legacy.model.adapter,
                version=legacy.model.model_id,
                status="completed",
            )
        )

    provenance = Provenance(
        engine=engine_name,
        method=method,
        model_id=legacy.model.model_id if legacy.model else None,
        source_hash=asset.sha256,
        coordinate_space=CoordinateSpace.PIXEL,
    )

    return PerceptionResult(
        job_id=job_id or str(legacy.request_id),
        input=PerceptionInput(
            name=asset.source_name,
            input_type=asset.media_type.value
            if hasattr(asset.media_type, "value")
            else str(asset.media_type),
            sha256=asset.sha256,
        ),
        page=PerceptionPage(page_number=1, width=asset.width, height=asset.height),
        regions=regions,
        text_blocks=text_blocks,
        measurements=measurements,
        claims=claims,
        issues=issues,
        engines=engines,
        status=legacy.status if hasattr(legacy.status, "value") else Status.COMPLETED,
        provenance=provenance,
    )


def ocr_to_text_blocks(ocr_result: dict[str, Any]) -> list[TextBlock]:
    """Convert OCR output into perception TextBlocks."""
    blocks: list[TextBlock] = []
    for span in ocr_result.get("spans", []):
        box = span.get("box")
        bbox = None
        if isinstance(box, (list, tuple)) and len(box) == 4:
            bbox = BBox(
                x_min=float(box[0]),
                y_min=float(box[1]),
                x_max=float(box[2]),
                y_max=float(box[3]),
                space=CoordinateSpace.PIXEL,
            )
        conf = span.get("confidence")
        status = (
            EvidenceStatus.OCR_DETECTED
            if (conf is None or conf >= 60)
            else EvidenceStatus.UNVERIFIED
        )
        blocks.append(
            TextBlock(
                text=span.get("text", ""),
                bbox=bbox,
                source="ocr",
                engine=ocr_result.get("engine", "tesseract"),
                confidence=conf,
                confidence_basis="tesseract",
                status=status,
            )
        )
    # Need BBox import
    return blocks


def _normalize_source_type(value: Any) -> SourceType:
    """Normalize a source value to a SourceType enum.

    - SourceType enum values are returned unchanged.
    - Valid string values ("cv", "ocr", "vlm", "metadata", "video_sampler",
      "unknown") are converted via ``SourceType(value)``.
    - Genuinely unknown strings are mapped to ``SourceType.UNKNOWN`` and the
      original value is NOT lost (callers preserve it in metadata).
    - ``None`` or unsupported runtime types map to ``SourceType.UNKNOWN``.
    """
    if isinstance(value, SourceType):
        return value
    if isinstance(value, str):
        try:
            return SourceType(value)
        except ValueError:
            return SourceType.UNKNOWN
    return SourceType.UNKNOWN


def _is_uuid(value: str) -> bool:
    """Check if a string is a valid UUID."""
    try:
        UUID(value)
        return True
    except (ValueError, AttributeError):
        return False


def _preserve_conflict(attrs: dict[str, Any], key: str, value: Any) -> None:
    """Preserve a conflicting value under ``key``, chaining with numeric suffix if needed.

    Ensures that an existing ``key`` (or ``key_2``, ``key_3``, …) is never
    silently overwritten. The new value is stored under the first available
    slot.
    """
    if key not in attrs:
        attrs[key] = value
        return
    # Chain: key, key_2, key_3, ...
    suffix = 2
    while f"{key}_{suffix}" in attrs:
        suffix += 1
    attrs[f"{key}_{suffix}"] = value


# Source type → EvidenceStatus mapping.
_SOURCE_TO_STATUS: dict[SourceType, EvidenceStatus] = {
    SourceType.VLM: EvidenceStatus.MODEL_INFERRED,
    SourceType.CV: EvidenceStatus.MEASURED,
    SourceType.OCR: EvidenceStatus.OCR_DETECTED,
    # METADATA describes file properties or processing context, not a visual
    # measurement. Classified as UNVERIFIED (deterministic but not measured).
    SourceType.METADATA: EvidenceStatus.UNVERIFIED,
    # VIDEO_SAMPLER records frame extraction/sampling activity, not a visual
    # measurement. Classified as UNVERIFIED.
    SourceType.VIDEO_SAMPLER: EvidenceStatus.UNVERIFIED,
    # UNKNOWN source: cannot be classified. Explicitly unverified.
    SourceType.UNKNOWN: EvidenceStatus.UNVERIFIED,
}


def finding_to_claim(finding: Finding) -> Claim:
    """Convert a legacy Finding to a perception Claim.

    Preserves: statement (from description/label), source (from source_type),
    confidence, evidence_refs (UUID → str), attributes (via Claim.attributes).

    Status is determined by source type (see _SOURCE_TO_STATUS):
    CV → MEASURED, OCR → OCR_DETECTED, VLM → MODEL_INFERRED,
    METADATA → UNVERIFIED, VIDEO_SAMPLER → UNVERIFIED,
    UNKNOWN → UNVERIFIED.

    Fields that cannot be mapped directly:
    - finding_id (UUID) → claim_id (str): converted via str().
    - category, label: stored in Claim.attributes.
    - source_type (SourceType enum) → source (str): uses .value. For unknown
      sources, Claim.source is normalized to "unknown". The original source
      string is preserved in Claim.attributes["original_source_type"], NOT in
      Claim.source.
    - attributes: merged into Claim.attributes (not lost).
    - Status is derived from source type via _SOURCE_TO_STATUS mapping,
      not always MODEL_INFERRED.
    """
    source_type = _normalize_source_type(finding.source_type)
    source_str = source_type.value

    # Preserve original value when normalization produced UNKNOWN.
    original_source_str = (
        finding.source_type.value
        if hasattr(finding.source_type, "value")
        else str(finding.source_type)
        if finding.source_type is not None
        else ""
    )

    status = _SOURCE_TO_STATUS.get(source_type, EvidenceStatus.UNVERIFIED)

    # Preserve unmappable fields in attributes.
    attrs: dict[str, Any] = dict(finding.attributes) if finding.attributes else {}
    # Authoritative Finding fields take precedence over conflicting attributes.
    # Conflicting original attribute values are preserved under reserved keys.
    # If the reserved key already exists, chain with a numeric suffix.
    if "category" in attrs and attrs["category"] != finding.category:
        _preserve_conflict(attrs, "original_category", attrs["category"])
    attrs["category"] = finding.category
    if "label" in attrs and attrs["label"] != finding.label:
        _preserve_conflict(attrs, "original_label", attrs["label"])
    attrs["label"] = finding.label
    # source_type is authoritative: normalized source_str always wins.
    # Preserve conflicting original attribute value under original_source_type.
    if "source_type" in attrs and attrs["source_type"] != source_str:
        _preserve_conflict(attrs, "original_source_type", attrs["source_type"])
    attrs["source_type"] = source_str
    if source_type == SourceType.UNKNOWN and original_source_str not in (
        "",
        SourceType.UNKNOWN.value,
    ):
        _preserve_conflict(attrs, "original_source_type", original_source_str)

    return Claim(
        claim_id=str(finding.finding_id),
        statement=finding.description or finding.label or finding.category,
        source=source_str,
        status=status,
        confidence=finding.confidence,
        confidence_basis=finding.attributes.get("confidence_basis") if finding.attributes else None,
        evidence_refs=[str(r) for r in finding.evidence_refs],
        attributes=attrs,
        parent_evidence_ids=list(finding.parent_evidence_ids)
        if hasattr(finding, "parent_evidence_ids")
        else [],
    )


def claim_to_finding(claim: Claim) -> Finding:
    """Convert a perception Claim to a legacy Finding.

    Preserves: statement → description/label, source → source_type (best effort),
    confidence, evidence_refs (str → UUID, only valid UUIDs).

    Fields that cannot be mapped directly:
    - claim_id (str) → finding_id (UUID): converted if valid UUID, else new UUID.
    - status (EvidenceStatus) → stored in attributes["status"].
    - confidence_basis → stored in attributes["confidence_basis"].
    - source (str) → source_type (SourceType): best-effort; unknown sources
      use SourceType.UNKNOWN (not VLM) and original is preserved in
      attributes["original_source"]. The source_conversion diagnostic is
      "converted_to_source_type_unknown".
    - Invalid evidence_refs (non-UUID strings) are preserved in
      attributes["invalid_evidence_refs"], not silently discarded.
    - Claim.attributes are merged into Finding.attributes.
    - Reserved keys (status, confidence_basis, original_source,
      source_conversion, invalid_evidence_refs) are protected from overwrite
      by arbitrary Claim.attributes.
    """
    source_type = _normalize_source_type(claim.source)
    source_known = source_type != SourceType.UNKNOWN or claim.source in (
        SourceType.UNKNOWN.value,
        "unknown",
    )

    finding_id = UUID(claim.claim_id) if _is_uuid(claim.claim_id) else uuid4()

    evidence_refs: list[UUID] = []
    invalid_refs: list[str] = []
    for ref in claim.evidence_refs:
        if _is_uuid(ref):
            evidence_refs.append(UUID(ref))
        else:
            invalid_refs.append(ref)

    attrs: dict[str, Any] = {
        "status": str(claim.status),
        "confidence_basis": claim.confidence_basis,
    }
    # Preserve Claim.attributes (structured metadata), but protect reserved keys.
    reserved_keys = {
        "status",
        "confidence_basis",
        "original_source",
        "source_conversion",
        "invalid_evidence_refs",
    }
    if claim.attributes:
        for key, value in claim.attributes.items():
            if key in reserved_keys:
                _preserve_conflict(attrs, f"attr_{key}", value)
            else:
                if key in attrs:
                    _preserve_conflict(attrs, key, value)
                else:
                    attrs[key] = value
    # Document source conversion loss.
    if not source_known:
        attrs["original_source"] = claim.source
        attrs["source_conversion"] = "converted_to_source_type_unknown"
    # Document invalid evidence refs (not silently discarded).
    if invalid_refs:
        attrs["invalid_evidence_refs"] = invalid_refs

    return Finding(
        finding_id=finding_id,
        category="claim",
        label=claim.statement[:80] if claim.statement else "",
        description=claim.statement,
        source_type=source_type,
        confidence=claim.confidence,
        evidence_refs=evidence_refs,
        attributes=attrs,
        parent_evidence_ids=list(claim.parent_evidence_ids),
    )


# ---- Conversion diagnostics (B3) ------------------------------------------


def finding_to_claim_with_diagnostics(
    finding: Finding,
) -> tuple[Claim, ConversionResult]:
    """Convert Finding to Claim with structured diagnostics."""
    claim = finding_to_claim(finding)
    preserved = [
        "statement",
        "source",
        "confidence",
        "evidence_refs",
        "attributes",
        "parent_evidence_ids",
    ]
    transformed = [
        "finding_id->claim_id (UUID->str)",
        "source_type->source (enum->str)",
        "status (derived from source)",
    ]
    omitted = ["category (stored in attributes)", "label (stored in attributes)"]
    unavailable: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    if not finding.description and not finding.label and not finding.category:
        warnings.append("No statement could be derived (description, label, category all empty)")
    orig = finding.attributes.get("original_source_type") or str(finding.source_type)
    if finding.source_type == SourceType.UNKNOWN and orig not in ("unknown",):
        warnings.append("Unknown source type preserved as original_source_type=" + repr(orig))

    success = True
    if finding is None:
        success = False
        errors.append("Input finding is None")

    result = ConversionResult(
        success=success,
        source_type="Finding",
        destination_type="Claim",
        preserved_fields=preserved,
        transformed_fields=transformed,
        omitted_fields=omitted,
        unavailable_fields=unavailable,
        warnings=warnings,
        errors=errors,
        schema_version="1.0.0",
    )
    return claim, result


def claim_to_finding_with_diagnostics(
    claim: Claim,
) -> tuple[Finding, ConversionResult]:
    """Convert Claim to Finding with structured diagnostics."""
    finding = claim_to_finding(claim)
    preserved = [
        "statement->description",
        "source->source_type (best effort)",
        "confidence",
        "evidence_refs (valid UUIDs)",
    ]
    transformed = [
        "claim_id->finding_id (str->UUID if valid, else new UUID)",
        "status->attributes",
        "confidence_basis->attributes",
    ]
    omitted = ["category (set to 'claim')", "label (derived from statement)"]
    unavailable: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    if claim.claim_id and not _is_uuid(claim.claim_id):
        warnings.append(
            "claim_id " + repr(claim.claim_id) + " is not a valid UUID; new UUID generated"
        )
    invalid_refs = [r for r in claim.evidence_refs if not _is_uuid(r)]
    if invalid_refs:
        warnings.append("Invalid evidence refs preserved in attributes: " + str(invalid_refs))
    if claim.source and claim.source not in [s.value for s in SourceType]:
        warnings.append("Unknown source " + repr(claim.source) + " mapped to SourceType.UNKNOWN")

    success = True
    if claim is None:
        success = False
        errors.append("Input claim is None")

    result = ConversionResult(
        success=success,
        source_type="Claim",
        destination_type="Finding",
        preserved_fields=preserved,
        transformed_fields=transformed,
        omitted_fields=omitted,
        unavailable_fields=unavailable,
        warnings=warnings,
        errors=errors,
        schema_version="1.0.0",
    )
    return finding, result


def evidence_to_provenance_with_diagnostics(
    evidence: Evidence,
) -> tuple[Provenance, ConversionResult]:
    """Convert Evidence to Provenance with structured diagnostics."""
    prov = Provenance.from_evidence(evidence)
    preserved = ["method", "parent_evidence_ids"]
    transformed: list[str] = []
    omitted = [
        "engine (defaulted to 'unknown')",
        "model_id (defaulted to None)",
        "source_hash (defaulted to None)",
    ]
    unavailable = [
        "engine",
        "model_id",
        "source_hash",
        "coordinate_space",
        "duration_ms",
        "model_digest",
        "adapter",
    ]
    warnings = [
        "Evidence does not carry engine, model_id, source_hash, or coordinate_space; these default to unknown/None"
    ]
    errors: list[str] = []

    success = True
    if evidence is None:
        success = False
        errors.append("Input evidence is None")

    result = ConversionResult(
        success=success,
        source_type="Evidence",
        destination_type="Provenance",
        preserved_fields=preserved,
        transformed_fields=transformed,
        omitted_fields=omitted,
        unavailable_fields=unavailable,
        warnings=warnings,
        errors=errors,
        schema_version="1.0.0",
    )
    return prov, result


def provenance_to_record_with_diagnostics(
    prov: Provenance,
) -> tuple[Any, ConversionResult]:
    """Convert domain Provenance to ProvenanceRecord with structured diagnostics."""
    from uvie.domain.evidence_envelope import ProvenanceRecord

    record = ProvenanceRecord.from_domain_provenance(prov)
    preserved = [
        "engine",
        "method",
        "model_id",
        "model_digest",
        "adapter",
        "source_hash",
        "duration_ms",
        "preprocessing",
        "parent_evidence_ids",
        "transformation_history",
    ]
    transformed = ["coordinate_space (enum->str)", "timestamp (datetime->str)"]
    omitted: list[str] = []
    unavailable: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    success = True
    if prov is None:
        success = False
        errors.append("Input provenance is None")

    result = ConversionResult(
        success=success,
        source_type="Provenance",
        destination_type="ProvenanceRecord",
        preserved_fields=preserved,
        transformed_fields=transformed,
        omitted_fields=omitted,
        unavailable_fields=unavailable,
        warnings=warnings,
        errors=errors,
        schema_version="1.0.0",
    )
    return record, result


def record_to_provenance_with_diagnostics(
    record: Any,
) -> tuple[Provenance, ConversionResult]:
    """Convert ProvenanceRecord to domain Provenance with structured diagnostics."""
    prov = record.to_domain_provenance()
    preserved = [
        "engine",
        "method",
        "model_id",
        "model_digest",
        "adapter",
        "source_hash",
        "duration_ms",
        "preprocessing",
        "parent_evidence_ids",
        "transformation_history",
    ]
    transformed = [
        "coordinate_space (str->enum, fallback PIXEL)",
        "timestamp (str->datetime, fallback now)",
    ]
    omitted: list[str] = []
    unavailable: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    if record.coordinate_space not in [cs.value for cs in CoordinateSpace]:
        warnings.append(
            "Invalid coordinate_space " + repr(record.coordinate_space) + "; defaulted to PIXEL"
        )
    if record.timestamp:
        try:
            from datetime import datetime

            datetime.fromisoformat(record.timestamp)
        except (ValueError, TypeError):
            warnings.append(
                "Invalid timestamp " + repr(record.timestamp) + "; defaulted to now(UTC)"
            )

    success = True
    if record is None:
        success = False
        errors.append("Input record is None")

    result = ConversionResult(
        success=success,
        source_type="ProvenanceRecord",
        destination_type="Provenance",
        preserved_fields=preserved,
        transformed_fields=transformed,
        omitted_fields=omitted,
        unavailable_fields=unavailable,
        warnings=warnings,
        errors=errors,
        schema_version="1.0.0",
    )
    return prov, result
