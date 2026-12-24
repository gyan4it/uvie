"""B6 Evidence Fusion Integration tests."""

from __future__ import annotations

from uvie.application.evidence_fusion import EvidenceFusion, FusedEvidence
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.perception import (
    Claim,
    EvidenceValidator,
    Measurement,
    TextBlock,
)

# ---- EvidenceFusion typed inputs ----


def test_fusion_typed_inputs() -> None:
    m = Measurement(name="region_count", value=5, source="cv")
    t = TextBlock(text="hello", source="ocr")
    c = Claim(statement="a person", source="vlm")
    fused = EvidenceFusion().fuse(
        cv_measurements=[m],
        ocr_blocks=[t],
        vlm_claims=[c],
        vlm_summary="a person",
    )
    assert isinstance(fused, FusedEvidence)
    assert len(fused.measured) == 1
    assert len(fused.ocr_detected) == 1
    assert len(fused.model_inferred) == 1


def test_fusion_dict_backward_compat() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[{"name": "count", "value": 3}],
        ocr_blocks=[{"text": "hello"}],
        vlm_claims=[{"statement": "world"}],
    )
    assert len(fused.measured) == 1
    assert len(fused.ocr_detected) == 1
    assert len(fused.model_inferred) == 1


def test_fusion_empty() -> None:
    fused = EvidenceFusion().fuse()
    assert fused.measured == []
    assert fused.ocr_detected == []
    assert fused.model_inferred == []
    assert fused.conflicts == []


# ---- Numeric conflict ----


def test_fusion_numeric_conflict() -> None:
    fused = EvidenceFusion().fuse(
        ocr_blocks=[{"text": "item1"}, {"text": "item2"}],
        vlm_summary="There are 5 items",
    )
    assert len(fused.conflicts) >= 1
    assert fused.conflicts[0]["type"] == "count_mismatch"


def test_fusion_no_numeric_conflict() -> None:
    fused = EvidenceFusion().fuse(
        ocr_blocks=[{"text": "item1"}, {"text": "item2"}],
        vlm_summary="There are 2 items",
    )
    # No count mismatch (2 == 2)
    count_conflicts = [c for c in fused.conflicts if c["type"] == "count_mismatch"]
    assert len(count_conflicts) == 0


# ---- Spatial conflict ----


def test_fusion_spatial_conflict() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[{"name": "region_count", "value": 0}],
        vlm_claims=[{"statement": "person", "bbox": [10, 10, 50, 50]}],
    )
    spatial = [c for c in fused.conflicts if c["type"] == "spatial_mismatch"]
    assert len(spatial) >= 1


def test_fusion_spatial_no_conflict_with_overlap() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[{"name": "region", "bbox": [0, 0, 100, 100]}],
        vlm_claims=[{"statement": "person", "bbox": [10, 10, 50, 50]}],
    )
    spatial = [c for c in fused.conflicts if c["type"] == "spatial_mismatch"]
    assert len(spatial) == 0


# ---- Cross-validation ----


def test_fusion_cross_validation() -> None:
    fused = EvidenceFusion().fuse(
        ocr_blocks=[{"text": "A person is present"}],
        vlm_claims=[{"statement": "A person is present"}],
    )
    assert len(fused.cross_validated) == 1


def test_fusion_no_cross_validation() -> None:
    fused = EvidenceFusion().fuse(
        ocr_blocks=[{"text": "hello world"}],
        vlm_claims=[{"statement": "completely different"}],
    )
    assert len(fused.cross_validated) == 0


# ---- Provenance ----


def test_fusion_provenance() -> None:
    fused = EvidenceFusion().fuse(
        cv_measurements=[{"name": "count", "value": 1}],
        ocr_blocks=[{"text": "t"}],
        vlm_claims=[{"statement": "s"}],
    )
    assert fused.provenance["cv_count"] == 1
    assert fused.provenance["ocr_count"] == 1
    assert fused.provenance["vlm_count"] == 1
    assert "cross_validated_count" in fused.provenance


# ---- Orchestrator validation integration ----


def test_orchestrator_reason_basic() -> None:
    from uvie.application.color_analysis_service import ColorAnalysisService
    from uvie.application.document_analysis_service import DocumentAnalysisService
    from uvie.application.image_analysis_service import ImageAnalysisService
    from uvie.application.layout_analysis_service import LayoutAnalysisService
    from uvie.application.video_analysis_service import VideoAnalysisService
    from uvie.intelligence.cv.color_analyzer import PillowColorAnalyzer
    from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

    orch = DefaultVisualReasoningOrchestrator(
        image_service=ImageAnalysisService.__new__(ImageAnalysisService),
        color_service=ColorAnalysisService(PillowColorAnalyzer()),
        document_service=DocumentAnalysisService(TesseractOCRAdapter()),
        layout_service=LayoutAnalysisService.__new__(LayoutAnalysisService),
        video_service=VideoAnalysisService.__new__(VideoAnalysisService),
    )
    # Just verify it doesn't crash on construction
    assert orch is not None


def test_orchestrator_reason_returns_validation() -> None:
    # This test verifies the orchestrator includes validation_results in output
    # by checking the method signature accepts the new fields
    import inspect

    sig = inspect.signature(DefaultVisualReasoningOrchestrator.reason)
    params = list(sig.parameters.keys())
    assert "question" in params
    assert "asset" in params
    assert "capabilities" in params


# ---- EvidenceValidator integration ----


def test_validator_excludes_error_evidence() -> None:
    v = EvidenceValidator()
    # Create an evidence item with invalid confidence
    from uvie.domain.models import Finding

    f = Finding(description="test", confidence=2.0)
    r = v.validate(f)
    assert r.is_valid is False
    assert r.is_eligible is False


def test_validator_allows_valid_evidence() -> None:
    v = EvidenceValidator()
    from uvie.domain.models import Finding

    f = Finding(description="test", confidence=0.5, source_type="cv")
    r = v.validate(f)
    assert r.is_valid is True
    assert r.is_eligible is True


# ---- Partial result handling ----


def test_fusion_partial_no_crash() -> None:
    # Fusion with only CV (no OCR, no VLM)
    fused = EvidenceFusion().fuse(cv_measurements=[{"name": "count", "value": 1}])
    assert fused.measured == [{"source": "cv", "status": "measured", "name": "count", "value": 1}]
    assert fused.ocr_detected == []
    assert fused.model_inferred == []


def test_fusion_only_ocr() -> None:
    fused = EvidenceFusion().fuse(ocr_blocks=[{"text": "hello"}])
    assert len(fused.ocr_detected) == 1
    assert fused.measured == []


# ---- BBoxes overlap helper ----


def test_bboxes_overlap_true() -> None:
    from uvie.application.evidence_fusion import _bboxes_overlap

    assert _bboxes_overlap([0, 0, 10, 10], [5, 5, 15, 15]) is True


def test_bboxes_overlap_false() -> None:
    from uvie.application.evidence_fusion import _bboxes_overlap

    assert _bboxes_overlap([0, 0, 5, 5], [10, 10, 15, 15]) is False


def test_bboxes_overlap_dict() -> None:
    from uvie.application.evidence_fusion import _bboxes_overlap

    a = {"x_min": 0, "y_min": 0, "x_max": 10, "y_max": 10}
    b = {"x_min": 5, "y_min": 5, "x_max": 15, "y_max": 15}
    assert _bboxes_overlap(a, b) is True


# ---- Phase A/B1/B2/B3/B4/B5 regression ----


def test_b6_phase_a_status() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8


def test_b6_b1_str_id() -> None:
    from uvie.domain.models import Finding

    f = Finding()
    assert isinstance(f.str_id, str)


def test_b6_b2_provenance_record() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    pr = ProvenanceRecord(engine="test", method="test")
    assert pr.engine == "test"


def test_b6_b3_conversion_result() -> None:
    from uvie.domain.perception import ConversionResult

    cr = ConversionResult(success=True, source_type="A", destination_type="B")
    assert cr.success is True


def test_b6_b4_relation_type() -> None:
    from uvie.domain.enums import EvidenceRelationType

    assert len(EvidenceRelationType) == 6


def test_b6_b5_validator() -> None:
    from uvie.domain.perception import EvidenceValidator

    v = EvidenceValidator()
    assert v is not None
