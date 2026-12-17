from uuid import uuid4

from uvie.application.perception_adapter import to_perception_result
from uvie.domain.enums import EvidenceStatus
from uvie.domain.models import AnalysisResult, MediaAsset, ModelMetadata
from uvie.domain.perception import PerceptionResult


def test_perception_result_defaults() -> None:
    result = PerceptionResult()
    assert result.schema_version == "2.0"
    assert result.status == "completed"
    assert result.regions == []
    assert result.text_blocks == []
    assert result.measurements == []
    assert result.claims == []
    assert result.issues == []
    assert result.engines == []
    assert result.provenance is not None


def test_perception_result_to_dict() -> None:
    result = PerceptionResult(job_id="job-1", status="completed")
    data = result.to_dict()
    assert data["schema_version"] == "2.0"
    assert data["job_id"] == "job-1"
    assert data["status"] == "completed"
    assert isinstance(data["regions"], list)


def test_evidence_status_values() -> None:
    assert EvidenceStatus.MEASURED.value == "measured"
    assert EvidenceStatus.CONTRADICTED.value == "contradicted"


def test_adapter_conversion() -> None:
    asset = MediaAsset(source_name="test.png", sha256="abc123", width=10, height=10)
    legacy = AnalysisResult(
        request_id=uuid4(),
        summary="A summary",
        limitations=["lim1"],
        model=ModelMetadata(adapter="ollama", model_id="m1", runtime="ollama"),
        measurements={"count": 5},
    )
    pr = to_perception_result(legacy, asset, job_id="job-42")
    assert pr.schema_version == "2.0"
    assert pr.job_id == "job-42"
    assert pr.input.name == "test.png"
    assert pr.input.sha256 == "abc123"
    assert len(pr.claims) == 1
    assert pr.claims[0].statement == "A summary"
    assert len(pr.measurements) == 1
    assert pr.measurements[0].name == "count"
    assert pr.measurements[0].value == 5
    assert len(pr.issues) == 1
    assert pr.issues[0].code == "LEGACY"
    assert len(pr.engines) == 1
    assert pr.engines[0].name == "ollama"
