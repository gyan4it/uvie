"""B2 Provenance Architecture tests."""

from __future__ import annotations

from uvie.domain.enums import CoordinateSpace
from uvie.domain.evidence_envelope import ProvenanceRecord
from uvie.domain.models import Evidence
from uvie.domain.perception import Provenance

# ---- Domain Provenance construction ----


def test_provenance_basic() -> None:
    p = Provenance(engine="opencv", method="contour_detection")
    assert p.engine == "opencv"
    assert p.method == "contour_detection"
    assert p.model_id is None
    assert p.coordinate_space == CoordinateSpace.PIXEL
    assert p.source_hash is None
    assert p.preprocessing == []
    assert p.parent_evidence_ids == []
    assert p.transformation_history == []
    assert p.model_digest is None
    assert p.adapter is None
    assert p.duration_ms is None


def test_provenance_all_fields() -> None:
    p = Provenance(
        engine="ollama",
        method="generate",
        model_id="qwen2.5vl:3b",
        model_digest="abc123",
        adapter="ollama",
        coordinate_space=CoordinateSpace.PIXEL,
        source_hash="sha256hash",
        duration_ms=1500.0,
        preprocessing=["resize_1024"],
        parent_evidence_ids=["parent1"],
        transformation_history=["resized"],
    )
    assert p.model_id == "qwen2.5vl:3b"
    assert p.duration_ms == 1500.0
    assert p.parent_evidence_ids == ["parent1"]
    assert p.transformation_history == ["resized"]


def test_provenance_timestamp_default() -> None:
    p = Provenance(engine="test", method="test")
    assert p.timestamp is not None
    assert p.timestamp.tzinfo is not None


def test_provenance_frozen() -> None:
    p = Provenance(engine="test", method="test")
    try:
        p.engine = "other"  # type: ignore[misc]
        raise AssertionError()
    except (AttributeError, TypeError):
        pass


# ---- ProvenanceRecord serialization ----


def test_provenance_record_defaults() -> None:
    pr = ProvenanceRecord()
    assert pr.engine == "unknown"
    assert pr.method == "unknown"
    assert pr.model_id is None
    assert pr.coordinate_space == "pixel"
    assert pr.preprocessing == []
    assert pr.parent_evidence_ids == []
    assert pr.transformation_history == []


def test_provenance_record_roundtrip_json() -> None:
    import json

    pr = ProvenanceRecord(engine="opencv", method="contour", duration_ms=100.0)
    data = pr.model_dump()
    s = json.dumps(data)
    assert "opencv" in s
    pr2 = ProvenanceRecord.model_validate_json(s)
    assert pr2.engine == "opencv"
    assert pr2.duration_ms == 100.0


def test_provenance_record_validation() -> None:
    # Valid
    pr = ProvenanceRecord(engine="test", method="test", duration_ms=50.0)
    assert pr.duration_ms == 50.0
    # Invalid duration (negative is allowed, no constraint)
    pr2 = ProvenanceRecord(engine="test", method="test", duration_ms=-1.0)
    assert pr2.duration_ms == -1.0


# ---- Conversion: domain -> record ----


def test_from_domain_provenance() -> None:
    p = Provenance(
        engine="ollama",
        method="generate",
        model_id="qwen2.5vl:3b",
        model_digest="abc123",
        duration_ms=2000.0,
        preprocessing=["resize"],
        parent_evidence_ids=["p1"],
        transformation_history=["t1"],
    )
    pr = ProvenanceRecord.from_domain_provenance(p)
    assert pr.engine == "ollama"
    assert pr.method == "generate"
    assert pr.model_id == "qwen2.5vl:3b"
    assert pr.model_digest == "abc123"
    assert pr.duration_ms == 2000.0
    assert pr.preprocessing == ["resize"]
    assert pr.parent_evidence_ids == ["p1"]
    assert pr.transformation_history == ["t1"]
    assert pr.coordinate_space == "pixel"


def test_from_domain_provenance_unknown() -> None:
    p = Provenance(engine="unknown", method="unknown")
    pr = ProvenanceRecord.from_domain_provenance(p)
    assert pr.engine == "unknown"
    assert pr.method == "unknown"
    assert pr.model_id is None


# ---- Conversion: record -> domain ----


def test_to_domain_provenance() -> None:
    pr = ProvenanceRecord(
        engine="opencv",
        method="contour",
        coordinate_space="pixel",
        duration_ms=100.0,
        parent_evidence_ids=["p1"],
    )
    p = pr.to_domain_provenance()
    assert p.engine == "opencv"
    assert p.method == "contour"
    assert p.duration_ms == 100.0
    assert p.parent_evidence_ids == ["p1"]
    assert p.coordinate_space.value == "pixel"


def test_to_domain_provenance_invalid_coord_space() -> None:
    pr = ProvenanceRecord(engine="test", method="test", coordinate_space="invalid_space")
    p = pr.to_domain_provenance()
    assert p.coordinate_space.value == "pixel"  # fallback


# ---- Round-trip ----


def test_roundtrip_conversion() -> None:
    p = Provenance(
        engine="tesseract",
        method="adaptive",
        model_id=None,
        duration_ms=500.0,
        preprocessing=["deskew"],
        parent_evidence_ids=["r1"],
        transformation_history=["ocr_prep"],
    )
    pr = ProvenanceRecord.from_domain_provenance(p)
    p2 = pr.to_domain_provenance()
    assert p2.engine == p.engine
    assert p2.method == p.method
    assert p2.duration_ms == p.duration_ms
    assert p2.preprocessing == p.preprocessing
    assert p2.parent_evidence_ids == p.parent_evidence_ids
    assert p2.transformation_history == p.transformation_history


# ---- Provenance.from_evidence (B1 + B2) ----


def test_from_evidence_basic() -> None:
    ev = Evidence(method="tesseract")
    prov = Provenance.from_evidence(ev)
    assert prov.method == "tesseract"
    assert prov.engine == "unknown"
    assert prov.model_id is None
    assert prov.parent_evidence_ids == ev.parent_evidence_ids


def test_from_evidence_with_parents() -> None:
    ev = Evidence(method="opencv", parent_evidence_ids=["p1", "p2"])
    prov = Provenance.from_evidence(ev)
    assert prov.parent_evidence_ids == ["p1", "p2"]


# ---- EvidenceEnvelope provenance_record field ----


def test_envelope_provenance_record_optional() -> None:
    from uvie.domain.evidence_envelope import (
        EvidenceEnvelope,
        EvidenceTier,
        Source,
        SourceSubsystem,
    )

    env = EvidenceEnvelope(
        source=Source(subsystem=SourceSubsystem.UVIE, version="0.1", component="test"),
        tier=EvidenceTier.DETECTED,
    )
    assert env.provenance_record is None
    assert env.provenance == {}


def test_envelope_provenance_record_set() -> None:
    from uvie.domain.evidence_envelope import (
        EvidenceEnvelope,
        EvidenceTier,
        Source,
        SourceSubsystem,
    )

    pr = ProvenanceRecord(engine="test", method="test")
    env = EvidenceEnvelope(
        source=Source(subsystem=SourceSubsystem.UVIE, version="0.1", component="test"),
        tier=EvidenceTier.DETECTED,
        provenance_record=pr,
    )
    assert env.provenance_record is not None
    assert env.provenance_record.engine == "test"


# ---- Backward compat: EvidenceEnvelope provenance dict ----


def test_envelope_provenance_dict_still_works() -> None:
    from uvie.domain.evidence_envelope import (
        EvidenceEnvelope,
        EvidenceTier,
        Source,
        SourceSubsystem,
    )

    env = EvidenceEnvelope(
        source=Source(subsystem=SourceSubsystem.UVIE, version="0.1", component="test"),
        tier=EvidenceTier.DETECTED,
        provenance={"model_id": "test-model", "custom": "value"},
    )
    assert env.provenance["model_id"] == "test-model"
    assert env.provenance["custom"] == "value"
    assert env.provenance_record is None


# ---- Phase A regression ----


def test_b2_phase_a_status() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8
    pr = ProvenanceRecord()
    assert pr.coordinate_space == "pixel"
