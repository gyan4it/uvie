"""Unit tests for the result normaliser."""

from uuid import uuid4

from uvie.application.result_normalizer import DefaultResultNormalizer
from uvie.domain.models import (
    AnalysisRequest,
    AnalysisResult,
    Evidence,
    Finding,
    ModelObservation,
    SourceType,
    Task,
)


def test_normalize_maps_observation_to_result() -> None:
    normalizer = DefaultResultNormalizer()
    request = AnalysisRequest(
        task=Task.IMAGE_ANALYZE,
        question="Describe it.",
        asset_ref=uuid4(),
    )
    observation = ModelObservation(
        summary="A chart.",
        findings=[
            Finding(
                category="ui",
                label="button",
                description="Submit button.",
                source_type=SourceType.VLM,
            )
        ],
        evidence=[Evidence(kind="image_region", asset_ref=uuid4())],
        measurements={"dominant_color_hex": "#ff0000"},
        limitations=["low resolution"],
        model_id="qwen2.5-vl:3b",
        runtime="ollama",
        timing_ms={"inference": 500},
    )

    result = normalizer.normalize(request, observation)

    assert isinstance(result, AnalysisResult)
    assert result.request_id == request.request_id
    assert result.api_version == "v1"
    assert result.task == Task.IMAGE_ANALYZE
    assert result.summary == "A chart."
    assert len(result.findings) == 1
    assert result.findings[0].label == "button"
    assert len(result.evidence) == 1
    assert result.evidence[0].kind == "image_region"
    assert result.measurements == {"dominant_color_hex": "#ff0000"}
    assert result.limitations == ["low resolution"]
    assert result.model is not None
    assert result.model.model_id == "qwen2.5-vl:3b"
    assert result.model.runtime == "ollama"
    assert result.model.adapter == "ollama"
    assert result.timing_ms == {"inference": 500}
