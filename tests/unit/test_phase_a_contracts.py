"""Phase A contract tests: Status enum, BBox alias, conversion functions, Provenance."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from uvie.application.perception_adapter import (
    claim_to_finding,
    finding_to_claim,
    to_perception_result,
)
from uvie.domain.enums import CoordinateSpace, EvidenceStatus, SourceType, Status
from uvie.domain.models import BoundingBox, Evidence, Finding, MediaAsset
from uvie.domain.perception import BBox, Claim, PerceptionResult, Provenance

# ---- Status enum ----


def test_status_enum_has_all_values() -> None:
    expected = {
        "pending",
        "running",
        "completed",
        "partial",
        "skipped",
        "failed",
        "cancelled",
        "error",
    }
    actual = {s.value for s in Status}
    assert actual == expected


def test_status_enum_preserves_existing() -> None:
    assert Status.COMPLETED.value == "completed"
    assert Status.ERROR.value == "error"


def test_status_is_str_enum() -> None:
    assert Status.COMPLETED == "completed"
    assert isinstance(Status.COMPLETED, str)


# ---- BBox alias ----


def test_bbox_is_bounding_box() -> None:
    assert BBox is BoundingBox


def test_bbox_construction_identical() -> None:
    bb = BoundingBox(x_min=1, y_min=2, x_max=3, y_max=4)
    bbox = BBox(x_min=1, y_min=2, x_max=3, y_max=4)
    assert bb == bbox
    assert bb.x_min == bbox.x_min
    assert bb.space == bbox.space


def test_bbox_coordinate_space() -> None:
    bbox = BBox(x_min=0, y_min=0, x_max=10, y_max=10, space=CoordinateSpace.NORMALISED)
    assert bbox.space == CoordinateSpace.NORMALISED


# ---- PerceptionResult status ----


def test_perception_result_status_default() -> None:
    pr = PerceptionResult()
    assert pr.status == Status.COMPLETED
    assert pr.status == "completed"


def test_perception_result_status_coercion_from_string() -> None:
    pr = PerceptionResult(status="partial")
    assert pr.status == Status.PARTIAL
    assert isinstance(pr.status, Status)


def test_perception_result_status_invalid_string() -> None:
    with pytest.raises(ValueError):
        PerceptionResult(status="nonexistent")


def test_perception_result_to_dict_status() -> None:
    pr = PerceptionResult(status=Status.FAILED)
    data = pr.to_dict()
    assert data["status"] == "failed"


def test_perception_result_to_dict_nested() -> None:
    pr = PerceptionResult(job_id="job-1", status=Status.COMPLETED)
    data = pr.to_dict()
    assert isinstance(data, dict)
    assert data["job_id"] == "job-1"
    assert data["status"] == "completed"
    assert isinstance(data["regions"], list)


# ---- Provenance.from_evidence ----


def test_provenance_from_evidence() -> None:
    ev = Evidence(
        evidence_id=uuid4(),
        kind="ocr",
        method="tesseract",
        limitations=["low confidence"],
    )
    prov = Provenance.from_evidence(ev)
    assert prov.method == "tesseract"
    assert prov.engine == "unknown"  # Evidence has no engine field
    assert prov.model_id is None


def test_provenance_from_evidence_with_engine() -> None:
    # Evidence doesn't have engine field, so from_evidence uses default
    ev = Evidence(method="opencv")
    prov = Provenance.from_evidence(ev)
    assert prov.method == "opencv"
    assert prov.engine == "unknown"


# ---- finding_to_claim ----


def test_finding_to_claim_basic() -> None:
    finding = Finding(
        finding_id=uuid4(),
        category="object",
        label="person",
        description="A person detected",
        source_type=SourceType.CV,
        confidence=0.9,
        evidence_refs=[uuid4()],
    )
    claim = finding_to_claim(finding)
    assert claim.claim_id == str(finding.finding_id)
    assert claim.statement == "A person detected"
    assert claim.source == "cv"
    assert claim.confidence == 0.9
    assert claim.status == EvidenceStatus.MEASURED  # CV source ÃƒÂ¢Ã¢â‚¬Â Ã¢â‚¬â„¢ MEASURED
    assert len(claim.evidence_refs) == 1


def test_finding_to_claim_empty_description() -> None:
    finding = Finding(category="region", label="box")
    claim = finding_to_claim(finding)
    assert claim.statement == "box"  # falls back to label


def test_finding_to_claim_no_description_or_label() -> None:
    finding = Finding(category="unknown")
    claim = finding_to_claim(finding)
    assert claim.statement == "unknown"  # falls back to category


# ---- claim_to_finding ----


def test_claim_to_finding_basic() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="A person is present",
        source="vlm",
        status=EvidenceStatus.MODEL_INFERRED,
        confidence=0.8,
        confidence_basis="model_logprob",
        evidence_refs=["ref1"],
    )
    finding = claim_to_finding(claim)
    assert finding.description == "A person is present"
    assert finding.label == "A person is present"[:80]
    assert finding.source_type == SourceType.VLM
    assert finding.confidence == 0.8
    assert finding.attributes["status"] == str(EvidenceStatus.MODEL_INFERRED)
    assert finding.attributes["confidence_basis"] == "model_logprob"


def test_claim_to_finding_uuid_claim_id() -> None:
    uid = uuid4()
    claim = Claim(claim_id=str(uid), statement="test")
    finding = claim_to_finding(claim)
    assert finding.finding_id == uid


def test_claim_to_finding_non_uuid_claim_id() -> None:
    claim = Claim(claim_id="not-a-uuid", statement="test")
    finding = claim_to_finding(claim)
    # Should generate a new UUID, not crash
    assert isinstance(finding.finding_id, UUID)


def test_claim_to_finding_invalid_source() -> None:
    claim = Claim(claim_id=str(uuid4()), statement="test", source="unknown_source")
    finding = claim_to_finding(claim)
    assert finding.source_type == SourceType.UNKNOWN  # no silent VLM attribution
    assert finding.attributes["original_source"] == "unknown_source"
    assert finding.attributes["source_conversion"] == "converted_to_source_type_unknown"


def test_claim_to_finding_evidence_refs() -> None:
    uid = uuid4()
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        evidence_refs=[str(uid), "not-a-uuid"],
    )
    finding = claim_to_finding(claim)
    assert len(finding.evidence_refs) == 1
    assert finding.evidence_refs[0] == uid


# ---- round-trip ----


def test_finding_claim_roundtrip() -> None:
    finding = Finding(
        finding_id=uuid4(),
        description="Round trip test",
        source_type=SourceType.CV,
        confidence=0.95,
    )
    claim = finding_to_claim(finding)
    finding2 = claim_to_finding(claim)
    assert finding2.description == finding.description
    assert finding2.confidence == finding.confidence
    assert finding2.source_type == finding.source_type


# ---- to_perception_result with Status ----


def test_to_perception_result_status() -> None:
    from uvie.domain.models import AnalysisResult

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(summary="test")
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.status == Status.COMPLETED
    assert pr.status == "completed"


# ---- JSON serialization ----


def test_to_dict_json_serializable() -> None:
    import json

    pr = PerceptionResult(job_id="j1", status=Status.PARTIAL)
    data = pr.to_dict()
    # Should not raise
    serialized = json.dumps(data, default=str)
    assert "partial" in serialized


def test_to_dict_datetime() -> None:
    pr = PerceptionResult()
    data = pr.to_dict()
    # provenance.timestamp should be ISO string
    if pr.provenance and pr.provenance.timestamp:
        assert isinstance(data["provenance"]["timestamp"], str)


# ---- Source-to-status mapping ----


def test_finding_to_claim_cv_source() -> None:
    finding = Finding(source_type=SourceType.CV, description="region")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.MEASURED


def test_finding_to_claim_ocr_source() -> None:
    finding = Finding(source_type=SourceType.OCR, description="text")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.OCR_DETECTED


def test_finding_to_claim_vlm_source() -> None:
    finding = Finding(source_type=SourceType.VLM, description="summary")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.MODEL_INFERRED


def test_finding_to_claim_metadata_source() -> None:
    finding = Finding(source_type=SourceType.METADATA, description="meta")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED


def test_finding_to_claim_video_sampler_source() -> None:
    finding = Finding(source_type=SourceType.VIDEO_SAMPLER, description="frame")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED


# ---- JSON serialization without default=str ----


def test_json_dumps_no_default() -> None:
    import json

    pr = PerceptionResult()
    data = pr.to_dict()
    # Must not raise even without default=str
    serialized = json.dumps(data)
    assert isinstance(serialized, str)
    assert "completed" in serialized


def test_json_dumps_nested_values() -> None:
    import json

    from uvie.domain.perception import BBox, Region

    # Add a region with bbox
    region = Region(
        region_id="r1", region_type="contour", bbox=BBox(x_min=1, y_min=2, x_max=3, y_max=4)
    )
    pr2 = PerceptionResult(regions=[region])
    data = pr2.to_dict()
    serialized = json.dumps(data)
    assert "r1" in serialized
    assert "contour" in serialized


def test_json_dumps_with_provenance() -> None:
    import json

    pr = PerceptionResult()
    data = pr.to_dict()
    serialized = json.dumps(data)
    assert "unknown" in serialized  # engine default


# ---- Status validation (unsupported types) ----


def test_status_invalid_int() -> None:
    with pytest.raises(ValueError):
        PerceptionResult(status=42)  # type: ignore[arg-type]


def test_status_invalid_none() -> None:
    with pytest.raises(ValueError):
        PerceptionResult(status=None)  # type: ignore[arg-type]


def test_status_invalid_list() -> None:
    with pytest.raises(ValueError):
        PerceptionResult(status=["completed"])  # type: ignore[arg-type]


def test_status_string_coercion_preserved() -> None:
    pr = PerceptionResult(status="skipped")
    assert pr.status == Status.SKIPPED
    assert isinstance(pr.status, Status)


# ---- Conversion edge cases ----


def test_finding_to_claim_preserves_attributes() -> None:
    finding = Finding(
        description="test",
        attributes={"foo": "bar", "count": 42},
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["foo"] == "bar"
    assert claim.attributes["count"] == 42


def test_finding_to_claim_preserves_category_label() -> None:
    finding = Finding(category="object", label="person", description="A person")
    claim = finding_to_claim(finding)
    assert claim.attributes["category"] == "object"
    assert claim.attributes["label"] == "person"


def test_claim_to_finding_preserves_status() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        status=EvidenceStatus.CONTRADICTED,
    )
    finding = claim_to_finding(claim)
    assert finding.attributes["status"] == str(EvidenceStatus.CONTRADICTED)


def test_claim_to_finding_preserves_attributes() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        attributes={"extra": "data"},
    )
    finding = claim_to_finding(claim)
    assert finding.attributes["extra"] == "data"


def test_claim_to_finding_preserves_confidence_basis() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        confidence_basis="tesseract",
    )
    finding = claim_to_finding(claim)
    assert finding.attributes["confidence_basis"] == "tesseract"


def test_claim_to_finding_invalid_refs_preserved() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        evidence_refs=["not-a-uuid", str(uuid4())],
    )
    finding = claim_to_finding(claim)
    assert len(finding.evidence_refs) == 1  # valid one
    assert "invalid_evidence_refs" in finding.attributes
    assert "not-a-uuid" in finding.attributes["invalid_evidence_refs"]


def test_claim_to_finding_unknown_source_preserved() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        source="totally_unknown",
    )
    finding = claim_to_finding(claim)
    assert finding.source_type == SourceType.UNKNOWN  # no silent VLM attribution
    assert finding.attributes["original_source"] == "totally_unknown"
    assert finding.attributes["source_conversion"] == "converted_to_source_type_unknown"


def test_finding_to_claim_roundtrip_full() -> None:
    finding = Finding(
        finding_id=uuid4(),
        category="object",
        label="person",
        description="A person detected",
        source_type=SourceType.CV,
        confidence=0.95,
        evidence_refs=[uuid4()],
        attributes={"foo": "bar"},
    )
    claim = finding_to_claim(finding)
    finding2 = claim_to_finding(claim)
    assert finding2.description == finding.description
    assert finding2.confidence == finding.confidence
    assert finding2.source_type == finding.source_type
    # attributes preserved (category, label, source_type, foo)
    assert finding2.attributes.get("category") == "object"
    assert finding2.attributes.get("foo") == "bar"
    # evidence_refs preserved
    assert len(finding2.evidence_refs) == 1
    assert finding2.evidence_refs[0] == finding.evidence_refs[0]


# ---- Consistency fix tests ----


def test_unknown_finding_source_claim_source_normalized() -> None:
    """Arbitrary unknown source â†’ Claim.source normalized to 'unknown'."""
    finding = Finding(source_type="arbitrary_unknown", description="test")
    claim = finding_to_claim(finding)
    assert claim.source == "unknown"
    assert claim.attributes["original_source_type"] == "arbitrary_unknown"


def test_unknown_finding_source_status_unverified() -> None:
    finding = Finding(source_type="arbitrary_unknown", description="test")
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED


def test_unknown_claim_source_conversion_diagnostic() -> None:
    claim = Claim(claim_id=str(uuid4()), statement="test", source="arbitrary_unknown")
    finding = claim_to_finding(claim)
    assert finding.source_type == SourceType.UNKNOWN
    assert finding.attributes["original_source"] == "arbitrary_unknown"
    assert finding.attributes["source_conversion"] == "converted_to_source_type_unknown"


def test_unknown_roundtrip_source_remains_unknown() -> None:
    finding = Finding(source_type="arbitrary_unknown", description="test")
    claim = finding_to_claim(finding)
    assert claim.source == "unknown"
    finding2 = claim_to_finding(claim)
    assert finding2.source_type == SourceType.UNKNOWN


def test_collision_original_category_preserved() -> None:
    finding = Finding(
        description="test",
        category="authoritative",
        attributes={"category": "conflict1", "original_category": "pre_existing"},
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["category"] == "authoritative"
    # Conflicting value preserved
    assert claim.attributes["original_category"] == "pre_existing"
    # New conflicting value chained (not overwriting)
    assert claim.attributes["original_category_2"] == "conflict1"


def test_collision_original_label_preserved() -> None:
    finding = Finding(
        description="test",
        label="authoritative",
        attributes={"label": "conflict1", "original_label": "pre_existing"},
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["label"] == "authoritative"
    assert claim.attributes["original_label"] == "pre_existing"
    assert claim.attributes["original_label_2"] == "conflict1"


def test_collision_attr_reserved_key_preserved() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        status=EvidenceStatus.CONTRADICTED,
        confidence_basis="original_basis",
        attributes={
            "status": "fake_status",
            "attr_status": "pre_existing_attr_status",
            "extra": "data",
        },
    )
    finding = claim_to_finding(claim)
    # Reserved key protected
    assert finding.attributes["status"] == str(EvidenceStatus.CONTRADICTED)
    # Conflicting attr_status value namespaced (original preserved)
    assert finding.attributes["attr_status"] == "fake_status"
    assert finding.attributes["attr_status_2"] == "pre_existing_attr_status"
    # Non-reserved preserved
    assert finding.attributes["extra"] == "data"


# ---- Source normalization tests ----


def test_normalize_source_type_enum_passthrough() -> None:
    from uvie.application.perception_adapter import _normalize_source_type

    assert _normalize_source_type(SourceType.CV) == SourceType.CV
    assert _normalize_source_type(SourceType.VLM) == SourceType.VLM


def test_normalize_source_type_valid_strings() -> None:
    from uvie.application.perception_adapter import _normalize_source_type

    assert _normalize_source_type("cv") == SourceType.CV
    assert _normalize_source_type("ocr") == SourceType.OCR
    assert _normalize_source_type("vlm") == SourceType.VLM
    assert _normalize_source_type("metadata") == SourceType.METADATA
    assert _normalize_source_type("video_sampler") == SourceType.VIDEO_SAMPLER


def test_normalize_source_type_unknown_string() -> None:
    from uvie.application.perception_adapter import _normalize_source_type

    assert _normalize_source_type("totally_unknown") == SourceType.UNKNOWN
    assert _normalize_source_type("") == SourceType.UNKNOWN


def test_normalize_source_type_none() -> None:
    from uvie.application.perception_adapter import _normalize_source_type

    assert _normalize_source_type(None) == SourceType.UNKNOWN


def test_normalize_source_type_unsupported() -> None:
    from uvie.application.perception_adapter import _normalize_source_type

    assert _normalize_source_type(42) == SourceType.UNKNOWN
    assert _normalize_source_type(["cv"]) == SourceType.UNKNOWN


def test_finding_to_claim_string_source_cv() -> None:
    finding = Finding(source_type="cv", description="region")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.MEASURED
    assert claim.source == "cv"


def test_finding_to_claim_string_source_ocr() -> None:
    finding = Finding(source_type="ocr", description="text")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.OCR_DETECTED
    assert claim.source == "ocr"


def test_finding_to_claim_string_source_vlm() -> None:
    finding = Finding(source_type="vlm", description="summary")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.MODEL_INFERRED
    assert claim.source == "vlm"


def test_finding_to_claim_string_source_metadata() -> None:
    finding = Finding(source_type="metadata", description="meta")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED
    assert claim.source == "metadata"


def test_finding_to_claim_string_source_video_sampler() -> None:
    finding = Finding(source_type="video_sampler", description="frame")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED
    assert claim.source == "video_sampler"


def test_finding_to_claim_string_source_unknown() -> None:
    finding = Finding(source_type="arbitrary_unknown", description="test")  # type: ignore[arg-type]
    claim = finding_to_claim(finding)
    assert claim.status == EvidenceStatus.UNVERIFIED
    assert claim.source == "unknown"
    assert claim.attributes["original_source_type"] == "arbitrary_unknown"


def test_to_perception_result_string_source_cv() -> None:
    from uvie.domain.models import AnalysisResult, Finding

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[Finding(description="region", source_type="cv")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.MEASURED


def test_to_perception_result_string_source_unknown() -> None:
    from uvie.domain.models import AnalysisResult, Finding

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[Finding(description="unknown", source_type="totally_unknown")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.UNVERIFIED


# ---- Source metadata consistency tests ----


def test_to_perception_result_string_source_ocr() -> None:
    from uvie.domain.models import AnalysisResult
    from uvie.domain.models import Finding as FindingCls

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[FindingCls(description="text", source_type="ocr")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.OCR_DETECTED


def test_to_perception_result_string_source_vlm() -> None:
    from uvie.domain.models import AnalysisResult
    from uvie.domain.models import Finding as FindingCls

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[FindingCls(description="summary", source_type="vlm")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.MODEL_INFERRED


def test_to_perception_result_string_source_metadata() -> None:
    from uvie.domain.models import AnalysisResult
    from uvie.domain.models import Finding as FindingCls

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[FindingCls(description="meta", source_type="metadata")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.UNVERIFIED


def test_to_perception_result_string_source_video_sampler() -> None:
    from uvie.domain.models import AnalysisResult
    from uvie.domain.models import Finding as FindingCls

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[FindingCls(description="frame", source_type="video_sampler")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.UNVERIFIED


def test_finding_to_claim_source_type_authoritative() -> None:
    finding = Finding(
        source_type=SourceType.CV, description="region", attributes={"source_type": "vlm"}
    )
    claim = finding_to_claim(finding)
    assert claim.source == "cv"
    assert claim.attributes["source_type"] == "cv"
    assert claim.attributes["original_source_type"] == "vlm"


def test_finding_to_claim_source_type_no_conflict() -> None:
    finding = Finding(
        source_type=SourceType.CV, description="region", attributes={"source_type": "cv"}
    )
    claim = finding_to_claim(finding)
    assert claim.source == "cv"
    assert claim.attributes["source_type"] == "cv"
    assert "original_source_type" not in claim.attributes


def test_finding_to_claim_source_type_collision_chain() -> None:
    finding = Finding(
        source_type=SourceType.CV,
        description="region",
        attributes={"source_type": "vlm", "original_source_type": "pre_existing"},
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["source_type"] == "cv"
    assert claim.attributes["original_source_type"] == "pre_existing"
    assert claim.attributes["original_source_type_2"] == "vlm"


def test_finding_to_claim_source_agreement() -> None:
    for st in (
        SourceType.CV,
        SourceType.OCR,
        SourceType.VLM,
        SourceType.METADATA,
        SourceType.VIDEO_SAMPLER,
        SourceType.UNKNOWN,
    ):
        finding = Finding(source_type=st, description="test")
        claim = finding_to_claim(finding)
        assert claim.source == claim.attributes["source_type"]


# ---- DEF-A1: to_perception_result source-based status ----


def test_to_perception_result_cv_finding() -> None:
    from uvie.domain.enums import SourceType
    from uvie.domain.models import AnalysisResult, Finding

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[Finding(description="region", source_type=SourceType.CV)])
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.MEASURED


def test_to_perception_result_ocr_finding() -> None:
    from uvie.domain.enums import SourceType
    from uvie.domain.models import AnalysisResult, Finding

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[Finding(description="text", source_type=SourceType.OCR)])
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.OCR_DETECTED


def test_to_perception_result_vlm_finding() -> None:
    from uvie.domain.enums import SourceType
    from uvie.domain.models import AnalysisResult, Finding

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult(findings=[Finding(description="summary", source_type=SourceType.VLM)])
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.MODEL_INFERRED


def test_to_perception_result_unknown_source() -> None:
    from uvie.domain.models import AnalysisResult

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    # Finding with unknown source type (string not in SourceType)
    lr = AnalysisResult(findings=[Finding(description="unknown", source_type="totally_unknown")])  # type: ignore[arg-type]
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions[0].status == EvidenceStatus.UNVERIFIED


def test_to_perception_result_empty() -> None:
    from uvie.domain.models import AnalysisResult

    asset = MediaAsset(source_name="test.png", sha256="abc", width=10, height=10)
    lr = AnalysisResult()
    pr = to_perception_result(lr, asset, job_id="j1")
    assert pr.regions == []
    assert pr.status == Status.COMPLETED


# ---- DEF-A4: collision protection ----


def test_finding_to_claim_no_collision() -> None:
    finding = Finding(description="test", category="cat", label="lbl", attributes={"foo": "bar"})
    claim = finding_to_claim(finding)
    assert claim.attributes["category"] == "cat"
    assert claim.attributes["label"] == "lbl"
    assert claim.attributes["foo"] == "bar"


def test_finding_to_claim_conflicting_category() -> None:
    finding = Finding(
        description="test", category="authoritative", attributes={"category": "conflicting"}
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["category"] == "authoritative"  # authoritative wins
    assert claim.attributes["original_category"] == "conflicting"  # preserved


def test_finding_to_claim_conflicting_label() -> None:
    finding = Finding(
        description="test", label="authoritative", attributes={"label": "conflicting"}
    )
    claim = finding_to_claim(finding)
    assert claim.attributes["label"] == "authoritative"
    assert claim.attributes["original_label"] == "conflicting"


def test_claim_to_finding_reserved_key_protection() -> None:
    claim = Claim(
        claim_id=str(uuid4()),
        statement="test",
        status=EvidenceStatus.CONTRADICTED,
        confidence_basis="original_basis",
        attributes={"status": "fake_status", "confidence_basis": "fake_basis", "extra": "data"},
    )
    finding = claim_to_finding(claim)
    # Reserved keys preserved
    assert finding.attributes["status"] == str(EvidenceStatus.CONTRADICTED)
    assert finding.attributes["confidence_basis"] == "original_basis"
    # Conflicting attribute values namespaced
    assert finding.attributes["attr_status"] == "fake_status"
    assert finding.attributes["attr_confidence_basis"] == "fake_basis"
    # Non-reserved preserved
    assert finding.attributes["extra"] == "data"


def test_collision_roundtrip() -> None:
    finding = Finding(
        description="test",
        category="cat",
        attributes={"category": "conflict", "unrelated": "value"},
    )
    claim = finding_to_claim(finding)
    finding2 = claim_to_finding(claim)
    assert finding2.attributes.get("category") == "cat"
    assert finding2.attributes.get("original_category") == "conflict"
    assert finding2.attributes.get("unrelated") == "value"
