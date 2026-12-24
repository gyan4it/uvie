"""Phase C1.4 — production provenance capture and evidence lineage.

Covers: domain provenance construction, real parent lineage, all five analysis
services, C1.3 VIRL diagnostics integration (no duplicate inference),
Provenance/ProvenanceRecord/EvidenceEnvelope conversion, MCP and REST
serialisation equivalence, and partial/failure behaviour.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.api.app import create_app
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.inference_reliability import (
    ReliabilityPolicy,
    ReliableVisionAdapter,
    VIRLInferenceError,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.perception_adapter import (
    claim_to_finding,
    finding_to_claim,
    finding_to_claim_with_diagnostics,
    provenance_to_record_with_diagnostics,
    record_to_provenance_with_diagnostics,
)
from uvie.application.provenance_capture import (
    asset_source_hash,
    build_provenance,
    diagnostics_callback,
    diagnostics_provenance_fields,
    envelope_for_provenance,
    evidence_to_dict,
    normalize_parent_ids,
    propagate_parent_ids,
    provenance_summary,
    provenance_to_dict,
    source_evidence,
    without_provenance,
)
from uvie.application.result_normalizer import DefaultResultNormalizer
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.virl import VisionInferenceReliabilityLayer
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.config import UvieConfig
from uvie.domain.enums import CoordinateSpace
from uvie.domain.models import (
    AnalysisRequest,
    AnalysisResult,
    Evidence,
    Finding,
    MediaAsset,
    ModelObservation,
    Task,
)
from uvie.domain.perception import Provenance
from uvie.domain.ports import (
    ColorAnalyzer,
    LayoutAnalyzer,
    OCRAdapter,
    TaskRouter,
    VideoProcessor,
    VisionModelAdapter,
)

VALID_JSON = '{"summary": "A chart.", "claims": [{"statement": "A chart is present."}]}'
VOLATILE_PROVENANCE_KEYS = ("timestamp", "duration_ms", "parent_evidence_ids")


# ---- Shared fakes ----------------------------------------------------------


class _FakeRouter(TaskRouter):
    def route(self, request: AnalysisRequest) -> str:
        return "fake"

    def supports(self, task: str) -> bool:
        return True

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def analyze_image(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def analyze_video(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


class _FakeAdapter(VisionModelAdapter):
    def __init__(self, observation: ModelObservation | None = None, error: Exception | None = None):
        self._observation = observation or ModelObservation(
            summary=VALID_JSON, model_id="fake:1", runtime="fake"
        )
        self._error = error
        self.calls = 0

    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake:1", "tasks": ["image.analyze"]}

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy"}

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        self.calls += 1
        if self._error is not None:
            raise self._error
        return self._observation

    def analyze_video(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


class _FakeOCR(OCRAdapter):
    def __init__(self, **overrides: Any) -> None:
        self._result: dict[str, Any] = {
            "engine": "tesseract",
            "engine_version": "5.4.0",
            "language": "eng",
            "preprocessing": ["grayscale"],
            "preprocessing_decision": None,
            "coordinate_transform": None,
            "comparison": None,
            "coordinate_space": "pixel",
            "text": "Invoice #1234",
            "spans": [{"text": "Invoice #1234", "box": [0, 0, 10, 5], "confidence": 90}],
            "lines": [],
            "reading_order": ["Invoice #1234"],
            "uncertain": [],
            "provenance": {
                "engine": "tesseract",
                "engine_version": "5.4.0",
                "language": "eng",
                "preprocessing": ["grayscale"],
                "coordinate_space": "pixel",
            },
        }
        self._result.update(overrides)

    def extract(self, asset: MediaAsset) -> dict[str, Any]:
        result = dict(self._result)
        # Mirror the real adapter: its own provenance uses the same values.
        provenance = dict(result["provenance"])
        provenance["preprocessing"] = list(result["preprocessing"])
        result["provenance"] = provenance
        return result

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


class _FakeLayout(LayoutAnalyzer):
    def analyze(self, asset: MediaAsset) -> dict[str, Any]:
        return {
            "coordinate_space": "pixel",
            "source_dimensions": {"width": 10, "height": 10},
            "region_count": 1,
            "regions": [{"region_id": "r1", "box": [0, 0, 5, 5], "area": 25}],
        }

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


class _FakeColor(ColorAnalyzer):
    def analyze(self, asset: MediaAsset, palette_size: int) -> dict[str, Any]:
        return {
            "algorithm": "median-cut",
            "colours": [{"rgb": [10, 20, 30], "hex": "#0a141e", "pixel_share": 1.0}],
        }

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


class _FakeVideo(VideoProcessor):
    def probe(self, path: str) -> MediaAsset:
        return MediaAsset(
            source_name="video.mp4",
            mime_type="video/mp4",
            width=64,
            height=48,
            duration_ms=3000,
            storage_ref=path,
        )

    def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float) -> list[MediaAsset]:
        return [
            MediaAsset(
                source_name="frame_0000.png",
                mime_type="image/png",
                width=64,
                height=48,
                duration_ms=500,
            ),
            MediaAsset(
                source_name="frame_0001.png",
                mime_type="image/png",
                width=64,
                height=48,
                duration_ms=1500,
            ),
        ]

    def cleanup(self, asset: MediaAsset) -> None:
        return None

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


def _image_file(path: Path) -> Path:
    Image.new("RGB", (12, 12), (10, 20, 30)).save(path)
    return path


def _asset(path: Path) -> MediaAsset:
    return MediaAsset(
        source_name=path.name, mime_type="image/png", storage_ref=str(path), width=12, height=12
    )


def _image_service(adapter: VisionModelAdapter | None = None) -> ImageAnalysisService:
    return ImageAnalysisService(
        _FakeRouter(), DefaultResultNormalizer(), {"fake": adapter or _FakeAdapter()}
    )


def _services() -> dict[str, Any]:
    return {
        "image_service": _image_service(),
        "color_service": ColorAnalysisService(_FakeColor()),
        "document_service": DocumentAnalysisService(_FakeOCR()),
        "layout_service": LayoutAnalysisService(_FakeLayout()),
        "video_service": VideoAnalysisService(_FakeVideo()),
    }


def _orchestrator(services: dict[str, Any] | None = None) -> DefaultVisualReasoningOrchestrator:
    return DefaultVisualReasoningOrchestrator(**(services or _services()))


def _stable(provenance: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in provenance.items() if k not in VOLATILE_PROVENANCE_KEYS}


# ---- 1. Provenance construction and conversion -----------------------------


def test_build_provenance_never_fabricates_identity() -> None:
    prov = build_provenance()
    assert prov.engine == "unknown"
    assert prov.method == "unknown"
    assert prov.model_id is None
    assert prov.model_digest is None
    assert prov.adapter is None
    assert prov.source_hash is None
    assert prov.duration_ms is None
    assert prov.parent_evidence_ids == []
    assert prov.transformation_history == []
    assert prov.preprocessing == []
    assert prov.coordinate_space == CoordinateSpace.PIXEL
    assert prov.timestamp is not None  # real capture time, not a fixed sentinel


def test_provenance_record_round_trip_preserves_all_twelve_fields() -> None:
    parents = [str(uuid4()), str(uuid4())]
    prov = build_provenance(
        engine="tesseract",
        method="ocr_extract",
        model_id=None,
        model_digest=None,
        adapter="TesseractOCRAdapter",
        coordinate_space="pixel",
        source_hash="ab" * 32,
        duration_ms=12.5,
        preprocessing=["grayscale"],
        parent_evidence_ids=parents,
        transformation_history=["ocr_boxes_mapped_to_source_coordinates"],
    )
    record, to_diag = provenance_to_record_with_diagnostics(prov)
    restored, from_diag = record_to_provenance_with_diagnostics(record)

    assert to_diag.success and from_diag.success
    assert set(to_diag.preserved_fields) == set(from_diag.preserved_fields)
    assert restored.engine == prov.engine
    assert restored.method == prov.method
    assert restored.adapter == prov.adapter
    assert restored.source_hash == prov.source_hash
    assert restored.duration_ms == prov.duration_ms
    assert restored.preprocessing == prov.preprocessing
    assert restored.parent_evidence_ids == parents
    assert restored.transformation_history == prov.transformation_history
    assert restored.coordinate_space == prov.coordinate_space
    assert restored.timestamp == prov.timestamp
    assert json.dumps(provenance_to_dict(prov))  # JSON serialisable


def test_asset_source_hash_is_real_and_bounded(tmp_path) -> None:
    import hashlib

    path = tmp_path / "img.png"
    path.write_bytes(b"uvie-c1_4")
    asset = MediaAsset(source_name="img.png", storage_ref=str(path))

    assert asset_source_hash(asset) == hashlib.sha256(b"uvie-c1_4").hexdigest()
    assert asset_source_hash(asset, max_bytes=2) is None  # too large: unavailable
    assert asset_source_hash(MediaAsset(source_name="missing.png")) is None
    supplied = MediaAsset(source_name="img.png", sha256="deadbeef")
    assert asset_source_hash(supplied) == "deadbeef"


def test_normalize_parent_ids_dedupes_orders_and_drops_self() -> None:
    first, second = uuid4(), uuid4()
    parent = Evidence(kind="video_source", method="video_probe")
    result = normalize_parent_ids(
        [first, str(second), parent, str(first), "", None], self_id=second
    )
    assert result == [str(first), parent.str_id]
    assert str(second) not in result  # self reference removed
    assert normalize_parent_ids(None) == []


def test_propagate_parent_ids_preserves_uuid_identity_across_conversions() -> None:
    finding = Finding(description="a chart", parent_evidence_ids=["p1"])
    parent = Evidence(kind="media_source", method="ocr_extract")

    updated = propagate_parent_ids(finding, [parent, parent, "p1"])
    assert updated.finding_id == finding.finding_id
    assert updated.parent_evidence_ids == ["p1", parent.str_id]

    claim = finding_to_claim(updated)
    assert claim.claim_id == str(finding.finding_id)
    assert claim.parent_evidence_ids == updated.parent_evidence_ids
    restored = claim_to_finding(claim)
    assert restored.finding_id == finding.finding_id
    assert restored.parent_evidence_ids == updated.parent_evidence_ids

    _, diagnostics = finding_to_claim_with_diagnostics(updated)
    assert "parent_evidence_ids" in diagnostics.preserved_fields


def test_envelope_carries_matching_typed_and_untyped_provenance() -> None:
    source = source_evidence(MediaAsset(source_name="img.png"), method="perception_pipeline_input")
    prov = build_provenance(
        engine="uvie",
        method="visual_reasoning_perception_pipeline",
        source_hash="ab" * 32,
        duration_ms=3.0,
        parent_evidence_ids=[source],
    )
    envelope = envelope_for_provenance(
        prov,
        observation={"job_id": "j1", "claim_count": 1},
        asset_id="asset-1",
        evidence_id="j1",
    )
    dumped = envelope.model_dump(mode="json")
    assert dumped["evidence_id"] == "j1"
    assert dumped["provenance_record"] is not None
    assert dumped["provenance"] == dumped["provenance_record"]
    assert dumped["provenance_record"]["parent_evidence_ids"] == [source.str_id]
    assert json.dumps(dumped)


def test_diagnostics_mapping_excludes_reliability_categories() -> None:
    from uvie.application.inference_reliability import InferenceDiagnostics

    diagnostics = InferenceDiagnostics(
        model_id="fake:1",
        outcome="success",
        duration_ms=42.0,
        timeout_occurred=True,
        retry_count=3,
        attempts=4,
        failure_category="MODEL_TIMEOUT",
        recovery_outcome="recovered_after_retry",
        deadline_exceeded=True,
        claim_count=2,
        schema_valid=True,
    )
    fields = diagnostics_provenance_fields(diagnostics)
    assert fields == {"model_id": "fake:1", "duration_ms": 42.0}
    assert diagnostics_provenance_fields(None) == {}


def test_without_provenance_only_strips_transport_projection() -> None:
    result = {"regions": [], "provenance": {"engine": "x"}, "source_evidence": {"evidence_id": "y"}}
    projected = without_provenance(result)
    assert projected == {"regions": []}
    assert result["provenance"] == {"engine": "x"}  # original untouched


# ---- 2. ImageAnalysisService + C1.3 VIRL -----------------------------------


def test_image_service_populates_real_provenance(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "img.png"))
    result = _image_service().analyze(AnalysisRequest(task=Task.IMAGE_ANALYZE), asset)

    prov = result.provenance
    assert isinstance(prov, Provenance)
    assert prov is not None
    assert prov.engine == "uvie"
    assert prov.method == "vlm_image_analysis"
    assert prov.adapter == "fake"
    assert prov.model_id == "fake:1"
    assert prov.source_hash == asset_source_hash(asset)
    assert prov.duration_ms is not None and prov.duration_ms >= 0
    assert prov.model_digest is None  # fake adapter exposes none: not invented
    assert prov.parent_evidence_ids == []


def test_image_service_preserves_supplied_parent_lineage(tmp_path) -> None:
    parent = source_evidence(_asset(_image_file(tmp_path / "img.png")), method="video_frame")
    result = _image_service().analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE),
        _asset(tmp_path / "img.png"),
        parent_evidence_ids=[parent, parent],
    )
    assert result.provenance is not None
    assert result.provenance.parent_evidence_ids == [parent.str_id]


def test_image_service_virl_diagnostics_without_duplicate_inference(tmp_path) -> None:
    records: list[Any] = []
    capture = diagnostics_callback()

    def on_diagnostics(diagnostics: Any) -> None:
        records.append(diagnostics)
        capture(diagnostics)

    underlying = _FakeAdapter()
    reliable = ReliableVisionAdapter(
        underlying,
        virl=VisionInferenceReliabilityLayer(model_id="fake:1", timeout_seconds=5.0),
        policy=ReliabilityPolicy(max_retries=0),
        on_diagnostics=on_diagnostics,
    )
    result = _image_service(reliable).analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE), _asset(_image_file(tmp_path / "img.png"))
    )

    assert underlying.calls == 1  # exactly one provider call
    assert len(records) == 1
    assert result.provenance is not None
    assert result.provenance.duration_ms == records[0].duration_ms
    assert result.provenance.model_id == "fake:1"
    # Reliability categories never leak into domain provenance.
    dumped = provenance_to_dict(result.provenance) or {}
    assert set(dumped) == {
        "engine",
        "method",
        "model_id",
        "model_digest",
        "adapter",
        "coordinate_space",
        "source_hash",
        "timestamp",
        "duration_ms",
        "preprocessing",
        "parent_evidence_ids",
        "transformation_history",
    }
    assert dumped["transformation_history"] == []


def test_image_service_failure_produces_no_provenance_result(tmp_path) -> None:
    from uvie.application.image_analysis_service import AdapterUnavailableError

    reliable = ReliableVisionAdapter(
        _FakeAdapter(error=AdapterUnavailableError("fake", "connection refused")),
        virl=VisionInferenceReliabilityLayer(model_id="fake:1", timeout_seconds=5.0),
        policy=ReliabilityPolicy(max_retries=0),
        on_diagnostics=diagnostics_callback(),
    )
    with pytest.raises(VIRLInferenceError) as excinfo:
        _image_service(reliable).analyze(
            AnalysisRequest(task=Task.IMAGE_ANALYZE), _asset(_image_file(tmp_path / "img.png"))
        )
    assert excinfo.value.code == "ADAPTER_UNAVAILABLE"
    assert excinfo.value.diagnostics.failure_category == "ADAPTER_UNAVAILABLE"


def test_image_service_custom_normalizer_contract_unchanged(tmp_path) -> None:
    class _Normalizer:
        def normalize(self, request: Any, observation: Any) -> Any:
            return object()  # not an AnalysisResult: must not crash

    service = ImageAnalysisService(_FakeRouter(), _Normalizer(), {"fake": _FakeAdapter()})
    result = service.analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE), _asset(_image_file(tmp_path / "img.png"))
    )
    assert type(result) is object


def test_image_service_cache_hit_records_real_cache_transformation(tmp_path) -> None:
    from uvie.application.cache import CacheManager

    service = ImageAnalysisService(
        _FakeRouter(),
        DefaultResultNormalizer(),
        {"fake": _FakeAdapter()},
        cache=CacheManager(tmp_path / "cache"),
    )
    asset = _asset(_image_file(tmp_path / "img.png"))
    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")
    first = service.analyze(request, asset)
    second = service.analyze(request, asset)

    assert first.provenance is not None
    assert first.provenance.transformation_history == []
    assert second.provenance is not None
    assert second.provenance.transformation_history == ["observation_loaded_from_vlm_cache"]
    assert second.provenance.source_hash == first.provenance.source_hash


# ---- 3. Document / Layout / Color services ---------------------------------


def test_document_service_provenance_and_lineage(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "doc.png"))
    result = DocumentAnalysisService(_FakeOCR()).read_document(asset)

    prov = result["provenance"]
    assert prov["engine"] == "tesseract"
    assert prov["engine_version"] == "5.4.0"  # original OCR key preserved
    assert prov["language"] == "eng"
    assert prov["method"] == "ocr_extract"
    assert prov["adapter"] == "_FakeOCR"
    assert prov["model_id"] is None and prov["model_digest"] is None
    assert prov["preprocessing"] == ["grayscale"]
    assert prov["source_hash"] == asset_source_hash(asset)
    assert prov["duration_ms"] >= 0
    assert prov["transformation_history"] == []  # no coordinate transform applied

    source = result["source_evidence"]
    assert prov["parent_evidence_ids"] == [source["evidence_id"]]
    assert UUID(source["evidence_id"])  # genuine UUID identity
    assert source["asset_ref"] == str(asset.asset_id)
    assert result["text"] == "Invoice #1234"


def test_document_service_records_real_coordinate_transform(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "doc.png"))
    result = DocumentAnalysisService(
        _FakeOCR(coordinate_transform={"scale": 2.0}, preprocessing=["upscale"])
    ).read_document(asset)
    assert result["provenance"]["transformation_history"] == [
        "ocr_boxes_mapped_to_source_coordinates"
    ]
    assert result["provenance"]["preprocessing"] == ["upscale"]


def test_document_service_invalid_input_raises_without_provenance(tmp_path) -> None:
    class _ValidatingOCR(_FakeOCR):
        def extract(self, asset: MediaAsset) -> dict[str, Any]:
            # Mirror the real adapter's input validation contract.
            if not asset.storage_ref or not Path(asset.storage_ref).exists():
                raise ValueError("Asset has no readable storage reference.")
            return super().extract(asset)

    service = DocumentAnalysisService(_ValidatingOCR())
    asset = MediaAsset(source_name="missing.png", storage_ref=str(tmp_path / "missing.png"))
    with pytest.raises(ValueError, match="no readable storage reference"):
        service.read_document(asset)


def test_layout_service_provenance_and_source_evidence(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "img.png"))
    result = LayoutAnalysisService(_FakeLayout()).analyze_layout(asset)

    prov = result["provenance"]
    assert prov["engine"] == "_FakeLayout"
    assert prov["adapter"] == "_FakeLayout"
    assert prov["method"] == "layout_analysis"
    assert prov["coordinate_space"] == "pixel"
    assert prov["model_id"] is None
    assert prov["source_hash"] == asset_source_hash(asset)
    assert prov["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]
    assert result["regions"] == [{"region_id": "r1", "box": [0, 0, 5, 5], "area": 25}]


def test_color_service_provenance_records_actual_palette_size(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "img.png"))
    result = ColorAnalysisService(_FakeColor()).analyze_colors(asset, palette_size=4)

    prov = result["provenance"]
    assert prov["method"] == "color_palette_extraction(palette_size=4)"
    assert prov["engine"] == "_FakeColor"
    assert prov["model_id"] is None
    assert prov["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]
    assert result["colours"][0]["hex"] == "#0a141e"


def test_services_accept_real_multi_parent_lineage(tmp_path) -> None:
    parents = [str(uuid4()), str(uuid4())]
    asset = _asset(_image_file(tmp_path / "img.png"))
    layout = LayoutAnalysisService(_FakeLayout()).analyze_layout(
        asset, parent_evidence_ids=[parents[0], parents[0], parents[1]]
    )
    color = ColorAnalysisService(_FakeColor()).analyze_colors(asset, parent_evidence_ids=parents)
    document = DocumentAnalysisService(_FakeOCR()).read_document(asset, parent_evidence_ids=parents)
    for result in (layout, color, document):
        assert result["provenance"]["parent_evidence_ids"] == parents
        assert "source_evidence" not in result  # no duplicate source invented


# ---- 4. VideoAnalysisService: video -> frame / temporal lineage ------------


def test_video_service_frame_lineage_and_timestamps(tmp_path) -> None:
    asset = MediaAsset(
        source_name="video.mp4", mime_type="video/mp4", storage_ref=str(tmp_path / "video.mp4")
    )
    result = VideoAnalysisService(_FakeVideo()).analyze_video(asset, max_frames=2, fps=1.0)

    source = result["source_evidence"]
    assert source["kind"] == "video_source"
    assert result["provenance"]["parent_evidence_ids"] == [source["evidence_id"]]
    assert result["provenance"]["method"] == "video_probe_and_frame_sampling"
    assert result["provenance"]["transformation_history"] == [
        "video_probe",
        "frame_sampling:opencv_uniform_sampling(max_frames=2,fps=1.0)",
    ]

    frames = result["frames"]
    assert [frame["timestamp_ms"] for frame in frames] == [500, 1500]
    assert len({frame["evidence_id"] for frame in frames}) == 2  # unique identities
    for frame in frames:
        assert frame["parent_evidence_ids"] == [source["evidence_id"]]
        assert frame["evidence_id"] != source["evidence_id"]  # no self reference

    evidence = result["evidence"]
    assert len(evidence) == 3  # source + two frames
    assert evidence[0]["evidence_id"] == source["evidence_id"]
    assert {record["evidence_id"] for record in evidence[1:]} == {
        frame["evidence_id"] for frame in frames
    }
    assert [record["timestamp_ms"] for record in evidence[1:]] == [500, 1500]


def test_video_service_reuses_caller_parents_without_new_source(tmp_path) -> None:
    parents = [str(uuid4()), str(uuid4())]
    result = VideoAnalysisService(_FakeVideo()).analyze_video(
        MediaAsset(source_name="video.mp4"), parent_evidence_ids=parents
    )
    assert "source_evidence" not in result
    assert result["provenance"]["parent_evidence_ids"] == parents
    assert len(result["evidence"]) == 2  # frames only
    for frame in result["frames"]:
        assert frame["parent_evidence_ids"] == parents


def test_video_service_empty_frame_result_keeps_honest_provenance(tmp_path) -> None:
    class _NoFrames(_FakeVideo):
        def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float) -> list[Any]:
            return []

    result = VideoAnalysisService(_NoFrames()).analyze_video(MediaAsset(source_name="video.mp4"))
    assert result["frames"] == []
    assert result["sampling"]["frame_count"] == 0
    assert len(result["evidence"]) == 1  # source only, no fabricated frames
    assert result["provenance"]["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]


# ---- 5. Orchestrator aggregation, envelope, partial results ----------------


def test_reason_aggregates_component_provenance_and_envelope(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "img.png"))
    result = _orchestrator().reason("What colour, text and layout is shown?", asset)

    provenance = result["provenance"]
    capabilities = {component["capability"] for component in provenance["components"]}
    assert capabilities == {"color", "document", "layout", "vlm"}
    assert provenance["not_captured"] == []
    source_id = provenance["source_evidence_id"]
    assert provenance["evidence_records"][0]["evidence_id"] == source_id
    assert source_id in provenance["parent_evidence_ids"]

    # Every component parent resolves to an emitted evidence record.
    record_ids = {record["evidence_id"] for record in provenance["evidence_records"]}
    for component in provenance["components"]:
        for parent in component["parent_evidence_ids"]:
            assert parent in record_ids or parent == source_id

    envelope = result["evidence_envelope"]
    assert envelope["provenance"] == envelope["provenance_record"]
    assert source_id in envelope["provenance_record"]["parent_evidence_ids"]
    assert envelope["provenance_record"]["duration_ms"] >= 0
    assert envelope["tier"] == "INTERPRETED"
    assert json.dumps(envelope)


def test_reason_partial_failure_marks_not_captured_and_keeps_evidence(tmp_path) -> None:
    services = _services()

    class _BrokenColor:
        def analyze_colors(self, asset: Any, palette_size: int = 8) -> dict[str, Any]:
            raise RuntimeError("colour analyzer unavailable")

    services["color_service"] = _BrokenColor()
    result = _orchestrator(services).reason(
        "What colour and text is shown?", tmp_path_asset(tmp_path)
    )

    assert result["status"] == "completed"
    assert result["provenance"]["not_captured"] == ["color"]
    capabilities = {component["capability"] for component in result["provenance"]["components"]}
    assert "color" not in capabilities
    assert "document" in capabilities  # valid partial evidence preserved
    assert result["extracted_text"]
    assert any("Colour analysis unavailable" in item for item in result["limitations"])


def test_reason_video_component_and_failure_not_captured(tmp_path) -> None:
    asset = MediaAsset(source_name="video.mp4", mime_type="video/mp4")
    result = _orchestrator().reason("What happens in the video?", asset)

    components = result["provenance"]["components"]
    video = next(component for component in components if component["capability"] == "video")
    assert video["method"] == "video_probe_and_frame_sampling"
    assert video["parent_evidence_ids"]
    record_ids = {record["evidence_id"] for record in result["provenance"]["evidence_records"]}
    assert set(video["parent_evidence_ids"]) <= record_ids

    services = _services()

    class _BrokenVideo:
        def analyze_video(
            self, asset: Any, max_frames: int = 12, fps: float = 1.0
        ) -> dict[str, Any]:
            raise RuntimeError("video processor unavailable")

    services["video_service"] = _BrokenVideo()
    failed = _orchestrator(services).reason("What happens in the video?", asset)
    assert failed["provenance"]["not_captured"] == ["video"]
    assert failed["status"] == "completed"


def tmp_path_asset(tmp_path: Path) -> MediaAsset:
    return _asset(_image_file(tmp_path / "img.png"))


def test_reason_perception_payload_shape_and_domain_provenance(tmp_path) -> None:
    asset = _asset(_image_file(tmp_path / "img.png"))
    perception, legacy = _orchestrator().reason_perception(asset, "Describe it.")

    # C1.1 transport parity contract: the v2.0 payload keeps its exact shape.
    assert "provenance" not in perception
    assert "evidence_envelope" not in perception
    for measurement in perception["measurements"]:
        if isinstance(measurement.get("value"), dict):
            assert "provenance" not in measurement["value"]
            assert "source_evidence" not in measurement["value"]
    for claim in perception["claims"]:
        assert set(claim) == {"statement", "source", "status"}

    # Domain provenance is captured on the legacy result instead.
    assert isinstance(legacy, AnalysisResult)
    assert legacy.provenance is not None
    assert legacy.provenance.method == "vlm_image_analysis"


def test_reason_perception_vlm_failure_keeps_deterministic_evidence(tmp_path) -> None:
    from uvie.application.image_analysis_service import AdapterUnavailableError

    services = _services()
    services["image_service"] = _image_service(
        _FakeAdapter(error=AdapterUnavailableError("fake", "down"))
    )
    perception, legacy = _orchestrator(services).reason_perception(
        _asset(_image_file(tmp_path / "img.png")), "Describe it."
    )

    assert legacy is None  # failed operation is not reported as a success
    assert perception["claims"] == []
    assert perception["vlm"]["used"] is False
    assert perception["text_blocks"]  # OCR evidence preserved
    assert perception["regions"]  # layout evidence preserved
    assert "provenance" not in perception


# ---- 6. MCP / REST serialisation equivalence -------------------------------


def _transports(tmp_path: Path, services: dict[str, Any]) -> tuple[ToolRegistry, TestClient]:
    orchestrator = _orchestrator(services)
    registry = ToolRegistry(
        image_service=services["image_service"],
        color_service=services["color_service"],
        document_service=services["document_service"],
        allowed_roots=[str(tmp_path)],
        video_service=services["video_service"],
        orchestrator=orchestrator,
    )
    app = create_app(
        config=UvieConfig(),
        image_service=services["image_service"],
        color_service=services["color_service"],
        document_service=services["document_service"],
        layout_service=services["layout_service"],
        video_service=services["video_service"],
        task_router=_FakeRouter(),
        result_normalizer=DefaultResultNormalizer(),
        adapters={},
        allowed_roots=[str(tmp_path)],
        orchestrator=orchestrator,
    )
    return registry, TestClient(app)


@pytest.mark.parametrize(
    ("tool", "route"),
    [
        ("uvie_read_document", "/v1/analyze/document"),
        ("uvie_extract_colors", "/v1/analyze/colors"),
    ],
)
def test_mcp_and_rest_expose_equivalent_provenance(tmp_path, tool, route) -> None:
    source = _image_file(tmp_path / "img.png")
    registry, client = _transports(tmp_path, _services())

    mcp = registry.call_tool(tool, {"source": str(source)})
    rest = client.post(route, json={"source": str(source)})

    assert mcp["status"] == "completed"
    assert rest.status_code == 200
    mcp_prov = mcp["result"]["provenance"]
    rest_prov = rest.json()["result"]["provenance"]
    assert _stable(mcp_prov) == _stable(rest_prov)
    assert mcp_prov["source_hash"] == rest_prov["source_hash"]
    assert mcp_prov["duration_ms"] >= 0 and rest_prov["duration_ms"] >= 0
    # Lineage is internally consistent within each payload.
    assert mcp_prov["parent_evidence_ids"] == [mcp["result"]["source_evidence"]["evidence_id"]]
    assert rest_prov["parent_evidence_ids"] == [
        rest.json()["result"]["source_evidence"]["evidence_id"]
    ]
    json.dumps(mcp)
    json.dumps(rest.json())


def test_rest_layout_and_visual_question_expose_provenance(tmp_path) -> None:
    source = _image_file(tmp_path / "img.png")
    _, client = _transports(tmp_path, _services())

    layout = client.post("/v1/analyze/layout", json={"source": str(source)})
    assert layout.status_code == 200
    layout_result = layout.json()["result"]
    assert layout_result["provenance"]["method"] == "layout_analysis"
    assert layout_result["provenance"]["parent_evidence_ids"] == [
        layout_result["source_evidence"]["evidence_id"]
    ]

    response = client.post(
        "/v1/analyze/visual_question",
        json={"source": str(source), "question": "What text is shown?"},
    )
    assert response.status_code == 200
    payload = response.json()["result"]
    capabilities = {component["capability"] for component in payload["provenance"]["components"]}
    assert "document" in capabilities
    assert payload["evidence_envelope"]["provenance_record"] is not None


def test_mcp_legacy_result_schema_has_no_new_keys(tmp_path) -> None:
    """Legacy MCP tools keep their frozen v1 response schema (C1.4 additive only)."""
    source = _image_file(tmp_path / "img.png")
    registry, _ = _transports(tmp_path, _services())

    for tool, arguments in (
        ("uvie_analyze_layout", {"source": str(source)}),
        ("uvie_visual_question", {"source": str(source), "question": "What is shown?"}),
    ):
        result = registry.call_tool(tool, arguments)
        assert result["status"] == "completed"
        assert set(result["result"]) == {
            "request_id",
            "api_version",
            "task",
            "summary",
            "findings",
            "measurements",
            "limitations",
            "model",
            "timing_ms",
        }


def test_mcp_and_rest_video_frame_lineage(tmp_path) -> None:
    source = tmp_path / "video.mp4"
    source.write_bytes(b"not-a-real-video")
    registry, client = _transports(tmp_path, _services())

    mcp = registry.call_tool("uvie_analyze_video", {"source": str(source)})
    rest = client.post("/v1/analyze/video", json={"source": str(source)})

    assert mcp["status"] == "completed"
    assert rest.status_code == 200
    # MCP wraps the service dict; REST returns it directly (historical contract).
    for result in (mcp["result"], rest.json()):
        source_id = result["source_evidence"]["evidence_id"]
        assert result["provenance"]["parent_evidence_ids"] == [source_id]
        assert [frame["timestamp_ms"] for frame in result["frames"]] == [500, 1500]
        for frame in result["frames"]:
            assert frame["parent_evidence_ids"] == [source_id]


# ---- 7. Summary helpers ----------------------------------------------------


def test_provenance_summary_aggregates_only_real_components() -> None:
    first = build_provenance(engine="uvie", method="a", parent_evidence_ids=["p1"])
    second = build_provenance(engine="uvie", method="b", parent_evidence_ids=["p1", "p2"])
    summary = provenance_summary([first, None, second, {}])
    assert len(summary["components"]) == 2
    assert summary["parent_evidence_ids"] == ["p1", "p2"]


def test_evidence_to_dict_preserves_identity_and_drops_self_parent() -> None:
    record = Evidence(kind="video_frame", method="opencv_uniform_sampling", timestamp_ms=500)
    dumped = evidence_to_dict(
        Evidence(
            evidence_id=record.evidence_id,
            kind=record.kind,
            method=record.method,
            timestamp_ms=500,
            parent_evidence_ids=[record.str_id, "parent-1", "parent-1"],
        )
    )
    assert dumped["evidence_id"] == record.str_id
    assert dumped["parent_evidence_ids"] == ["parent-1"]
    assert dumped["timestamp_ms"] == 500
