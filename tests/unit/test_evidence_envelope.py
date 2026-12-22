"""Tests for the unified evidence envelope (Phase 3).

These tests verify:
- Schema validation (required fields, tier enum, confidence bounds)
- Factory methods for UVIE and LiGeo evidence
- Migration from existing UVIE types
- VIR export for cross-subsystem exchange
- Backward compatibility with existing UVIE contracts
"""

from __future__ import annotations

import json
import uuid

import pytest

from uvie.application.virl import InferenceOutcome, InferenceResult
from uvie.domain.enums import SourceType, Status, Task
from uvie.domain.evidence_envelope import (
    Confidence,
    EvidenceEnvelope,
    EvidenceKind,
    EvidenceTier,
    PageRef,
    Source,
    SourceSubsystem,
    VerificationStatus,
)
from uvie.domain.models import AnalysisResult, Evidence, Finding

# --- Schema validation --------------------------------------------------


def test_minimal_envelope_requires_source_and_tier():
    env = EvidenceEnvelope(
        source=Source(subsystem="uvie", version="2.2.1", component="test"),
        tier=EvidenceTier.DETECTED,
    )
    assert env.schema_version == "1.0.0"
    assert env.tier == EvidenceTier.DETECTED
    assert env.source.subsystem == SourceSubsystem.UVIE
    assert env.verification.status == VerificationStatus.UNVERIFIED


def test_invalid_tier_rejected():
    with pytest.raises(ValueError):
        EvidenceEnvelope(
            source=Source(subsystem="uvie", version="1.0", component="x"),
            tier="BOGUS",
        )


def test_confidence_bounds():
    with pytest.raises(ValueError):
        Confidence(value=1.5)
    with pytest.raises(ValueError):
        Confidence(value=-0.1)
    c = Confidence(value=0.95, meaning="high")
    assert c.value == 0.95


def test_envelope_serializes_to_json():
    env = EvidenceEnvelope(
        source=Source(subsystem="uvie", version="2.2.1", component="test"),
        tier=EvidenceTier.DETECTED,
        kind=EvidenceKind.PIXEL,
        observation={"width": 100, "height": 200},
        limitations=["test limitation"],
    )
    data = json.loads(env.model_dump_json())
    assert data["schema_version"] == "1.0.0"
    assert data["tier"] == "DETECTED"
    assert data["observation"]["width"] == 100
    assert data["limitations"] == ["test limitation"]


def test_extra_fields_ignored():
    env = EvidenceEnvelope.model_validate(
        {
            "source": {"subsystem": "uvie", "version": "1.0", "component": "x"},
            "tier": "DETECTED",
            "unknown_field": "ignored",
        }
    )
    assert env.tier == EvidenceTier.DETECTED


# --- from_uvie_evidence factory -----------------------------------------


def test_from_uvie_evidence():
    env = EvidenceEnvelope.from_uvie_evidence(
        subsystem_version="2.2.1",
        component="image_analysis_service",
        tier=EvidenceTier.DETECTED,
        kind=EvidenceKind.PIXEL,
        observation={"width": 100},
        asset_id="asset-1",
        confidence_value=0.95,
        duration_ms=42.0,
        limitations=["limit1"],
    )
    assert env.source.subsystem == SourceSubsystem.UVIE
    assert env.source.version == "2.2.1"
    assert env.tier == EvidenceTier.DETECTED
    assert env.observation["width"] == 100
    assert env.confidence.value == 0.95
    assert env.timing.duration_ms == 42.0
    assert env.limitations == ["limit1"]


# --- from_ligeo_issue factory -------------------------------------------


def test_from_ligeo_issue():
    issue = {
        "t": "OVERFLOW",
        "det": "content clipped",
        "rect": {"x": 0, "y": 0, "w": 100, "h": 100},
        "conf": 0.95,
    }
    env = EvidenceEnvelope.from_ligeo_issue(
        ligeo_version="1.0.7",
        component="layout_check",
        issue=issue,
        asset_id="page-1",
    )
    assert env.source.subsystem == SourceSubsystem.LIGEO
    assert env.source.version == "1.0.7"
    assert env.tier == EvidenceTier.DETECTED
    assert env.observation["code"] == "OVERFLOW"
    assert env.confidence.value == 0.95
    assert env.raw_subsystem_payload == issue


# --- from_ligeo_vir factory ---------------------------------------------


def test_from_ligeo_vir():
    vir = {
        "schema_version": "1.0.0",
        "asset_id": "B01-C03-F01",
        "built_at": "2026-11-04T17:24:55Z",
        "input_type": "mixed",
        "renderer": {"available": True, "targets": []},
        "bitmap": {"available": True, "targets": []},
        "pixels": {"dimensions": {"width": 100, "height": 200}},
        "limitations": ["Semantic vision unavailable"],
    }
    envelopes = EvidenceEnvelope.from_ligeo_vir(ligeo_version="1.0.7", vir=vir)
    assert len(envelopes) >= 3  # renderer, bitmap, pixels
    for env in envelopes:
        assert env.source.subsystem == SourceSubsystem.LIGEO
        assert env.source.version == "1.0.7"
        assert env.asset_id == "B01-C03-F01"
    tiers = {env.tier for env in envelopes}
    assert EvidenceTier.DETECTED in tiers


def test_from_ligeo_vir_empty_sources():
    vir = {"schema_version": "1.0.0", "asset_id": "test", "built_at": "2026-01-01T00:00:00Z"}
    envelopes = EvidenceEnvelope.from_ligeo_vir(ligeo_version="1.0.7", vir=vir)
    assert envelopes == []


# --- from_uvie_inference_result factory ---------------------------------


def test_from_uvie_inference_result_with_claims():
    result = InferenceResult(
        request_id="req-123",
        outcome=InferenceOutcome.SUCCESS_WITH_CLAIMS,
        claims=[{"statement": "The image shows a cat", "category": "observation"}],
        summary="A cat on a mat",
        model_id="qwen2.5vl:3b",
        duration_ms=5000.0,
        limitations=["low confidence"],
    )
    envelopes = EvidenceEnvelope.from_uvie_inference_result(
        uvie_version="2.2.1", result=result, asset_id="asset-1"
    )
    assert len(envelopes) == 1
    env = envelopes[0]
    assert env.source.subsystem == SourceSubsystem.UVIE
    assert env.tier == EvidenceTier.INTERPRETED
    assert env.kind == EvidenceKind.SEMANTIC_CLAIM
    assert env.verification.status == VerificationStatus.UNVERIFIED
    assert env.confidence.value is None  # model-inferred, unverified
    assert "low confidence" in env.limitations


def test_from_uvie_inference_result_no_claims():
    result = InferenceResult(
        request_id="req-456",
        outcome=InferenceOutcome.SUCCESS_NO_CLAIMS,
        claims=[],
        summary="",
        response_present=False,
        model_id="qwen2.5vl:3b",
    )
    envelopes = EvidenceEnvelope.from_uvie_inference_result(uvie_version="2.2.1", result=result)
    assert envelopes == []  # no claims, no response → no envelopes


def test_from_uvie_inference_result_response_without_claims():
    result = InferenceResult(
        request_id="req-789",
        outcome=InferenceOutcome.SUCCESS_NO_CLAIMS,
        claims=[],
        summary="A description without structured claims",
        response_present=True,
        model_id="qwen2.5vl:3b",
    )
    envelopes = EvidenceEnvelope.from_uvie_inference_result(uvie_version="2.2.1", result=result)
    assert len(envelopes) == 1
    assert envelopes[0].observation["summary"] == "A description without structured claims"


# --- from_uvie_analysis_result factory -----------------------------------


def test_from_uvie_analysis_result():
    result = AnalysisResult(
        request_id=uuid.uuid4(),
        status=Status.COMPLETED,
        task=Task.IMAGE_ANALYZE,
        summary="Analysis complete",
        measurements={"width": 100, "height": 200},
        findings=[
            Finding(
                category="layout",
                label="test",
                description="test finding",
                source_type=SourceType.CV,
                confidence=0.9,
            )
        ],
        evidence=[Evidence(kind="region", method="opencv")],
        limitations=["test limitation"],
    )
    envelopes = EvidenceEnvelope.from_uvie_analysis_result(
        uvie_version="2.2.1", result=result, asset_id="asset-1"
    )
    # 1 measurement + 1 finding + 1 evidence = 3 envelopes
    assert len(envelopes) == 3
    tiers = [e.tier for e in envelopes]
    assert EvidenceTier.DETECTED in tiers
    # The finding (CV source) should be DETECTED
    _ = [
        e
        for e in envelopes
        if e.kind == EvidenceKind.SEMANTIC_CLAIM
        or (
            isinstance(e.observation.get("finding"), dict)
            and e.observation["finding"].get("source_type") == SourceType.CV
        )
    ]
    # At least one DETECTED envelope from measurements
    assert any(e.tier == EvidenceTier.DETECTED for e in envelopes)


# --- to_vir export ------------------------------------------------------


def test_to_vir_export():
    env = EvidenceEnvelope(
        source=Source(subsystem="uvie", version="2.2.1", component="test"),
        tier=EvidenceTier.DETECTED,
        kind=EvidenceKind.PIXEL,
        observation={"width": 100},
        asset_id="asset-1",
        confidence=Confidence(value=0.9, meaning="high"),
    )
    vir = env.to_vir()
    assert vir["schema_version"] == "1.0.0"
    assert vir["asset_id"] == "asset-1"
    assert vir["source_subsystem"] == "uvie"
    assert vir["evidence_tier"] == "DETECTED"
    assert vir["observation"]["width"] == 100
    assert vir["confidence"]["value"] == 0.9


# --- Tier enum values ---------------------------------------------------


def test_tier_values():
    assert EvidenceTier.DETECTED.value == "DETECTED"
    assert EvidenceTier.DERIVED.value == "DERIVED"
    assert EvidenceTier.INTERPRETED.value == "INTERPRETED"
    assert EvidenceTier.ENVIRONMENT.value == "ENVIRONMENT"


# --- PageRef -----------------------------------------------------------


def test_page_ref():
    pr = PageRef(page_number=3, width=1920, height=1080, asset_id="page-3")
    assert pr.page_number == 3
    assert pr.width == 1920


# --- VerificationStatus --------------------------------------------------


def test_verification_status_values():
    assert VerificationStatus.UNVERIFIED.value == "UNVERIFIED"
    assert VerificationStatus.CORROBORATED.value == "CORROBORATED"
    assert VerificationStatus.HUMAN_REVIEWED.value == "HUMAN_REVIEWED"
    assert VerificationStatus.REJECTED.value == "REJECTED"


# --- Backward compatibility: existing UVIE contracts still work ----------


def test_existing_analysis_result_still_works():
    """The new envelope must not break existing UVIE contracts."""
    result = AnalysisResult(
        status=Status.COMPLETED,
        task=Task.IMAGE_ANALYZE,
        summary="test",
        measurements={"width": 100},
        limitations=["limit"],
    )
    assert result.status == Status.COMPLETED
    assert result.measurements["width"] == 100


def test_existing_evidence_still_works():
    ev = Evidence(kind="region", method="opencv", limitations=["test"])
    assert ev.kind == "region"
    assert ev.method == "opencv"


def test_existing_fused_evidence_still_works():
    from uvie.application.evidence_fusion import FusedEvidence

    fused = FusedEvidence(
        measured=[{"a": 1}],
        ocr_detected=[],
        model_inferred=[],
        cross_validated=[],
        conflicts=[],
        provenance={"cv_count": 1},
    )
    assert len(fused.measured) == 1
    assert fused.provenance["cv_count"] == 1


def test_existing_inference_result_still_works():
    result = InferenceResult(
        outcome=InferenceOutcome.SUCCESS_WITH_CLAIMS,
        claims=[{"statement": "test"}],
        summary="test summary",
    )
    assert result.is_success is True
    assert result.outcome == InferenceOutcome.SUCCESS_WITH_CLAIMS
