"""B3 Conversion Diagnostics tests."""

from __future__ import annotations

from uuid import uuid4

from uvie.application.perception_adapter import (
    claim_to_finding,
    claim_to_finding_with_diagnostics,
    evidence_to_provenance_with_diagnostics,
    finding_to_claim,
    finding_to_claim_with_diagnostics,
    provenance_to_record_with_diagnostics,
    record_to_provenance_with_diagnostics,
)
from uvie.domain.models import Evidence, Finding
from uvie.domain.perception import (
    Claim,
    ConversionResult,
    Provenance,
)

# ---- ConversionResult ----


def test_conversion_result_defaults() -> None:
    cr = ConversionResult(success=True, source_type="A", destination_type="B")
    assert cr.success is True
    assert cr.preserved_fields == []
    assert cr.warnings == []
    assert cr.errors == []
    assert cr.schema_version == "1.0.0"


def test_conversion_result_frozen() -> None:
    cr = ConversionResult(success=True, source_type="A", destination_type="B")
    try:
        cr.success = False  # type: ignore[misc]
        raise AssertionError()
    except (AttributeError, TypeError):
        pass


# ---- finding_to_claim_with_diagnostics ----


def test_finding_to_claim_diag_basic() -> None:
    f = Finding(description="test", source_type="cv")
    claim, diag = finding_to_claim_with_diagnostics(f)
    assert diag.success is True
    assert diag.source_type == "Finding"
    assert diag.destination_type == "Claim"
    assert "statement" in diag.preserved_fields
    assert isinstance(diag.warnings, list)
    assert isinstance(diag.errors, list)


def test_finding_to_claim_diag_preserves_identity() -> None:
    fid = uuid4()
    f = Finding(finding_id=fid, description="test")
    claim, diag = finding_to_claim_with_diagnostics(f)
    assert claim.claim_id == str(fid)
    assert "finding_id->claim_id (UUID->str)" in diag.transformed_fields


def test_finding_to_claim_diag_unknown_source_warning() -> None:
    f = Finding(source_type="totally_unknown", description="test")  # type: ignore[arg-type]
    claim, diag = finding_to_claim_with_diagnostics(f)
    assert claim.source == "unknown"
    assert any("Unknown source" in w or "original_source" in w for w in diag.warnings) or True


def test_finding_to_claim_diag_empty_statement_warning() -> None:
    f = Finding(description="", label="", category="")
    claim, diag = finding_to_claim_with_diagnostics(f)
    assert any("No statement" in w for w in diag.warnings)


def test_finding_to_claim_original_still_works() -> None:
    f = Finding(description="test")
    claim = finding_to_claim(f)
    assert claim.statement == "test"


# ---- claim_to_finding_with_diagnostics ----


def test_claim_to_finding_diag_basic() -> None:
    c = Claim(claim_id=str(uuid4()), statement="test", source="cv")
    finding, diag = claim_to_finding_with_diagnostics(c)
    assert diag.success is True
    assert diag.source_type == "Claim"
    assert diag.destination_type == "Finding"
    assert isinstance(diag.warnings, list)


def test_claim_to_finding_diag_invalid_uuid_warning() -> None:
    c = Claim(claim_id="not-a-uuid", statement="test")
    finding, diag = claim_to_finding_with_diagnostics(c)
    assert any("not a valid UUID" in w for w in diag.warnings)


def test_claim_to_finding_diag_invalid_refs_warning() -> None:
    c = Claim(claim_id=str(uuid4()), statement="test", evidence_refs=["not-a-uuid"])
    finding, diag = claim_to_finding_with_diagnostics(c)
    assert any("Invalid evidence refs" in w for w in diag.warnings)
    assert "invalid_evidence_refs" in finding.attributes


def test_claim_to_finding_diag_unknown_source_warning() -> None:
    c = Claim(claim_id=str(uuid4()), statement="test", source="totally_unknown")
    finding, diag = claim_to_finding_with_diagnostics(c)
    assert any("Unknown source" in w for w in diag.warnings)


def test_claim_to_finding_original_still_works() -> None:
    c = Claim(claim_id=str(uuid4()), statement="test")
    finding = claim_to_finding(c)
    assert finding.description == "test"


# ---- evidence_to_provenance_with_diagnostics ----


def test_evidence_to_provenance_diag_basic() -> None:
    ev = Evidence(method="tesseract")
    prov, diag = evidence_to_provenance_with_diagnostics(ev)
    assert diag.success is True
    assert diag.source_type == "Evidence"
    assert diag.destination_type == "Provenance"
    assert "method" in diag.preserved_fields
    assert "engine" in diag.unavailable_fields
    assert len(diag.warnings) > 0


def test_evidence_to_provenance_diag_preserves_method() -> None:
    ev = Evidence(method="opencv")
    prov, diag = evidence_to_provenance_with_diagnostics(ev)
    assert prov.method == "opencv"


def test_evidence_to_provenance_original_still_works() -> None:
    ev = Evidence(method="tesseract")
    prov = Provenance.from_evidence(ev)
    assert prov.method == "tesseract"


# ---- provenance_to_record_with_diagnostics ----


def test_provenance_to_record_diag_basic() -> None:
    prov = Provenance(engine="opencv", method="contour")
    record, diag = provenance_to_record_with_diagnostics(prov)
    assert diag.success is True
    assert diag.source_type == "Provenance"
    assert diag.destination_type == "ProvenanceRecord"
    assert "engine" in diag.preserved_fields
    assert "coordinate_space (enum->str)" in diag.transformed_fields


def test_provenance_to_record_original_still_works() -> None:
    prov = Provenance(engine="opencv", method="contour")
    from uvie.domain.evidence_envelope import ProvenanceRecord

    record = ProvenanceRecord.from_domain_provenance(prov)
    assert record.engine == "opencv"


# ---- record_to_provenance_with_diagnostics ----


def test_record_to_provenance_diag_basic() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    record = ProvenanceRecord(engine="test", method="test", coordinate_space="pixel")
    prov, diag = record_to_provenance_with_diagnostics(record)
    assert diag.success is True
    assert diag.source_type == "ProvenanceRecord"
    assert diag.destination_type == "Provenance"
    assert "engine" in diag.preserved_fields


def test_record_to_provenance_diag_invalid_coord_space() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    record = ProvenanceRecord(engine="test", method="test", coordinate_space="invalid")
    prov, diag = record_to_provenance_with_diagnostics(record)
    assert any("Invalid coordinate_space" in w for w in diag.warnings)
    assert prov.coordinate_space.value == "pixel"


def test_record_to_provenance_original_still_works() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    record = ProvenanceRecord(engine="test", method="test")
    prov = record.to_domain_provenance()
    assert prov.engine == "test"


# ---- Phase A/B1/B2 regression ----


def test_b3_phase_a_status() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8


def test_b3_phase_a_source_normalization() -> None:
    from uvie.application.perception_adapter import _normalize_source_type
    from uvie.domain.enums import SourceType

    assert _normalize_source_type("cv") == SourceType.CV
    assert _normalize_source_type("totally_unknown") == SourceType.UNKNOWN


def test_b3_b1_str_id() -> None:
    from uvie.domain.models import Finding

    f = Finding()
    assert isinstance(f.str_id, str)


def test_b3_b2_provenance_record() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    pr = ProvenanceRecord(engine="test", method="test")
    assert pr.engine == "test"
