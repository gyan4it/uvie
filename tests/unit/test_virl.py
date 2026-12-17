"""Tests for Vision Inference Reliability Layer (VIRL)."""

from __future__ import annotations

from uvie.application.virl import (
    ClaimExtractor,
    InferenceOutcome,
    InferenceRequest,
    VisionInferenceReliabilityLayer,
)
from uvie.domain.models import MediaAsset


def test_claim_extractor_empty() -> None:
    claims, summary = ClaimExtractor.extract("")
    assert claims == []
    assert summary == ""


def test_claim_extractor_none() -> None:
    claims, summary = ClaimExtractor.extract(None)  # type: ignore[arg-type]
    assert claims == []
    assert summary == ""


def test_claim_extractor_whitespace() -> None:
    claims, summary = ClaimExtractor.extract("   \n  ")
    assert claims == []
    assert summary == ""


def test_claim_extractor_free_text() -> None:
    claims, summary = ClaimExtractor.extract("This is a description of the image.")
    assert len(claims) == 1
    assert claims[0]["statement"] == "This is a description of the image."
    assert claims[0]["category"] == "summary"
    assert claims[0]["source"] == "model"
    assert claims[0]["status"] == "model_inferred"


def test_claim_extractor_json() -> None:
    raw = '{"summary": "A table of contents", "claims": [{"statement": "TOC has 24 chapters", "category": "structure"}]}'
    claims, summary = ClaimExtractor.extract(raw)
    assert len(claims) == 1
    assert claims[0]["statement"] == "TOC has 24 chapters"
    assert claims[0]["category"] == "structure"
    assert summary == "A table of contents"


def test_claim_extractor_json_no_claims() -> None:
    raw = '{"summary": "A blank page"}'
    claims, summary = ClaimExtractor.extract(raw)
    assert len(claims) == 1
    assert claims[0]["statement"] == "A blank page"
    assert summary == "A blank page"


def test_claim_extractor_validate_claim_valid() -> None:
    assert ClaimExtractor.validate_claim({"statement": "test"}) is True


def test_claim_extractor_validate_claim_empty() -> None:
    assert ClaimExtractor.validate_claim({"statement": ""}) is False


def test_claim_extractor_validate_claim_missing() -> None:
    assert ClaimExtractor.validate_claim({}) is False


def test_claim_extractor_validate_claim_too_long() -> None:
    assert ClaimExtractor.validate_claim({"statement": "x" * 2001}) is False


def test_claim_extractor_validate_claims() -> None:
    claims = [{"statement": "valid"}, {"statement": ""}]
    valid, rejected = ClaimExtractor.validate_claims(claims)
    assert len(valid) == 1
    assert len(rejected) == 1


def test_virl_build_request() -> None:
    virl = VisionInferenceReliabilityLayer(model_id="test-model", prompt_version="v2")
    asset = MediaAsset(source_name="test.png", sha256="abc123", width=100, height=200)
    req = virl.build_request(asset, question="What is this?", options={"detail": "high"})
    assert req.asset_name == "test.png"
    assert req.asset_sha256 == "abc123"
    assert req.asset_width == 100
    assert req.asset_height == 200
    assert req.question == "What is this?"
    assert req.model_id == "test-model"
    assert req.prompt_version == "v2"
    assert req.inference_options == {"detail": "high"}


def test_virl_classify_empty_response() -> None:
    virl = VisionInferenceReliabilityLayer()
    outcome = virl.classify_response(None, 100.0)
    assert outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE


def test_virl_classify_whitespace() -> None:
    virl = VisionInferenceReliabilityLayer()
    outcome = virl.classify_response("   ", 100.0)
    assert outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE


def test_virl_classify_timeout() -> None:
    virl = VisionInferenceReliabilityLayer()
    outcome = virl.classify_response("some text", 100.0, timed_out=True)
    assert outcome == InferenceOutcome.FAILED_TIMEOUT


def test_virl_classify_transport_error() -> None:
    virl = VisionInferenceReliabilityLayer()
    outcome = virl.classify_response("some text", 100.0, transport_error="connection refused")
    assert outcome == InferenceOutcome.FAILED_TRANSPORT


def test_virl_classify_model_error() -> None:
    virl = VisionInferenceReliabilityLayer()
    outcome = virl.classify_response("some text", 100.0, model_error="model not found")
    assert outcome == InferenceOutcome.FAILED_MODEL


def test_virl_process_empty_response() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, None, 100.0)
    assert result.outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE
    assert result.response_present is False
    assert result.response_length == 0
    assert result.is_failure is True
    assert result.is_success is False


def test_virl_process_whitespace_response() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "   ", 100.0)
    assert result.outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE
    assert result.response_present is False


def test_virl_process_success_with_claims() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "This is a description.", 100.0)
    assert result.outcome == InferenceOutcome.SUCCESS_WITH_CLAIMS
    assert result.response_present is True
    assert result.response_length == 22
    assert len(result.claims) == 1
    assert result.claims[0]["statement"] == "This is a description."
    assert result.is_success is True


def test_virl_process_success_json() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    raw = '{"summary": "A table of contents", "claims": [{"statement": "TOC has 24 chapters", "category": "structure"}]}'
    result = virl.process_response(req, raw, 100.0)
    assert result.outcome == InferenceOutcome.SUCCESS_WITH_CLAIMS
    assert result.summary == "A table of contents"
    assert len(result.claims) == 1
    assert result.claims[0]["statement"] == "TOC has 24 chapters"


def test_virl_process_timeout() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "some text", 100.0, timed_out=True)
    assert result.outcome == InferenceOutcome.FAILED_TIMEOUT
    assert result.is_failure is True


def test_virl_process_transport_error() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "some text", 100.0, transport_error="connection refused")
    assert result.outcome == InferenceOutcome.FAILED_TRANSPORT
    assert result.error_class == "connection refused"


def test_virl_process_model_error() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "some text", 100.0, model_error="model not found")
    assert result.outcome == InferenceOutcome.FAILED_MODEL
    assert result.error_class == "model not found"


def test_virl_to_fusion_claims() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "A description.", 100.0)
    fusion_claims = virl.to_fusion_claims(result)
    assert len(fusion_claims) == 1
    assert fusion_claims[0]["statement"] == "A description."
    assert fusion_claims[0]["source"] == "model"
    assert fusion_claims[0]["status"] == "model_inferred"


def test_virl_to_fusion_claims_empty() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "", 100.0)
    fusion_claims = virl.to_fusion_claims(result)
    assert fusion_claims == []


def test_virl_result_to_dict() -> None:
    virl = VisionInferenceReliabilityLayer()
    req = virl.build_request(MediaAsset(source_name="test.png"))
    result = virl.process_response(req, "test", 100.0)
    d = result.to_dict()
    assert "request_id" in d
    assert "outcome" in d
    assert "is_success" in d
    assert d["outcome"] == "SUCCESS_WITH_CLAIMS"


def test_inference_request_to_dict() -> None:
    req = InferenceRequest(request_id="test-123", asset_name="test.png", model_id="test-model")
    d = req.to_dict()
    assert d["request_id"] == "test-123"
    assert d["asset_name"] == "test.png"
    assert d["model_id"] == "test-model"


def test_inference_outcome_values() -> None:
    assert len(InferenceOutcome) == 10
    assert InferenceOutcome.SUCCESS_WITH_CLAIMS.value == "SUCCESS_WITH_CLAIMS"
    assert InferenceOutcome.FAILED_EMPTY_RESPONSE.value == "FAILED_EMPTY_RESPONSE"
    assert InferenceOutcome.CANCELLED.value == "CANCELLED"
