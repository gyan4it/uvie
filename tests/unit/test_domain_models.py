"""Unit tests for domain models."""

from datetime import datetime
from uuid import UUID, uuid4

from uvie.domain.enums import (
    CoordinateSpace,
    MediaType,
    SourceType,
    Status,
    Task,
)
from uvie.domain.models import (
    AnalysisRequest,
    AnalysisResult,
    BoundingBox,
    Evidence,
    Finding,
    MediaAsset,
    ModelMetadata,
    ModelObservation,
)


def test_media_asset_defaults() -> None:
    asset = MediaAsset(source_name="screen.png", mime_type="image/png")
    assert isinstance(asset.asset_id, UUID)
    assert asset.media_type == MediaType.IMAGE
    assert asset.source_name == "screen.png"
    assert asset.mime_type == "image/png"
    assert isinstance(asset.created_at, datetime)


def test_bounding_box_pixel_space() -> None:
    box = BoundingBox(
        x_min=10,
        y_min=20,
        x_max=110,
        y_max=120,
        space=CoordinateSpace.PIXEL,
        source_width=800,
        source_height=600,
    )
    assert box.space == CoordinateSpace.PIXEL
    assert box.source_width == 800


def test_analysis_request_task_enum() -> None:
    req = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")
    assert req.task == Task.IMAGE_ANALYZE
    assert req.api_version == "v1"
    assert req.options == {}


def test_finding_source_type() -> None:
    finding = Finding(
        category="ui",
        label="button",
        description="A submit button.",
        source_type=SourceType.VLM,
        confidence=0.8,
    )
    assert finding.source_type == SourceType.VLM
    assert finding.confidence == 0.8
    assert finding.evidence_refs == []


def test_evidence_and_limitations() -> None:
    evidence = Evidence(
        kind="image_region",
        asset_ref=uuid4(),
        limitations=["coarse sampling"],
    )
    assert evidence.kind == "image_region"
    assert evidence.limitations == ["coarse sampling"]


def test_analysis_result_status_enum() -> None:
    result = AnalysisResult(task=Task.IMAGE_ANALYZE, summary="summary")
    assert result.status == Status.COMPLETED
    assert result.findings == []
    assert result.measurements == {}


def test_model_observation() -> None:
    obs = ModelObservation(
        summary="A chart.",
        model_id="qwen2.5-vl:3b",
        runtime="ollama",
        timing_ms={"inference": 500},
    )
    assert obs.summary == "A chart."
    assert obs.model_id == "qwen2.5-vl:3b"
    assert obs.timing_ms["inference"] == 500


def test_model_metadata() -> None:
    meta = ModelMetadata(adapter="ollama", model_id="qwen2.5-vl:3b")
    assert meta.adapter == "ollama"
    assert meta.prompt_version is None
