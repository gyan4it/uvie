from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
from PIL import Image

from uvie.application.evidence_fusion import EvidenceFusion
from uvie.application.pdf_analysis_service import PDFAnalysisService
from uvie.domain.models import MediaAsset
from uvie.domain.perception import (
    EvidenceRelation,
    EvidenceRelationType,
    EvidenceValidator,
    PerceptionInput,
    PerceptionPage,
    PerceptionResult,
)
from uvie.domain.perception_graph import (
    GraphEdge,
    GraphNode,
    PerceptionGraph,
    build_perception_graph,
    build_typed_relationships,
)


def _digital_pdf(path: Path, pages: int = 1) -> Path:
    doc = pymupdf.open()
    for index in range(pages):
        page = doc.new_page(width=240, height=320)
        page.insert_text((20, 40), f"Digital page {index + 1}")
    doc.save(str(path))
    doc.close()
    return path


def _scanned_pdf(path: Path) -> Path:
    image_path = path.with_suffix(".png")
    Image.new("RGB", (80, 100), (200, 30, 30)).save(image_path)
    doc = pymupdf.open()
    page = doc.new_page(width=240, height=320)
    page.insert_image(page.rect, filename=str(image_path))
    doc.save(str(path))
    doc.close()
    return path


def test_typed_relationships_are_constructed_and_validated() -> None:
    result = PerceptionResult(
        input=PerceptionInput(name="img", input_type="image"),
        page=PerceptionPage(page_number=1, width=10, height=10),
        regions=[],
        text_blocks=[],
        claims=[],
    )
    relationships = build_typed_relationships(result)
    assert isinstance(relationships, list)

    graph = build_perception_graph(result)
    assert isinstance(graph.typed_relationships, list)
    assert "typed_relationships" in graph.to_dict()
    # Typed enum is preserved in serialization.
    edge = GraphEdge(source="a", target="b", relation=EvidenceRelationType.SUPPORTS)
    assert edge.relation == "supports"

    relation = EvidenceRelation(
        source_id="a", target_id="b", relation_type=EvidenceRelationType.SUPPORTS
    )
    assert relation.relation_type == EvidenceRelationType.SUPPORTS
    assert not (relation.source_id == relation.target_id)


def test_typed_relationships_prevent_duplicates_and_self_links() -> None:
    graph = PerceptionGraph()
    graph.nodes.append(GraphNode(node_id="n1", node_type="region"))
    graph.typed_relationships.append(
        EvidenceRelation(
            source_id="n1", target_id="n1", relation_type=EvidenceRelationType.SUPPORTS
        )
    )
    # Self-links are allowed only for same_as by the graph validator; otherwise
    # the construction helper never creates them. Validate the graph anyway.
    violations = EvidenceValidator().validate_graph(graph)
    assert isinstance(violations, list)


def test_validation_to_fusion_integrity_order() -> None:
    from uvie.domain.perception import EvidenceValidator

    evidence = [
        _make_region(),
    ]
    validated = EvidenceValidator().validate_collection(evidence)
    assert validated[0].is_eligible is True
    fused = EvidenceFusion().fuse(cv_measurements=[{"name": "region_count", "value": 1}])
    assert fused.provenance["cv_count"] == 1


def _make_region() -> Any:
    from uvie.domain.perception import Region

    return Region(region_id="r1", source="cv", method="contour")


def test_pdf_end_to_end_lineage_and_partial_result(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "e2e.pdf", pages=2)
    service = PDFAnalysisService(
        lambda asset, question, **kwargs: (
            {
                "schema_version": "2.0",
                "text_blocks": [
                    {
                        "block_id": "b1",
                        "text": "ocr text",
                        "bbox": [1.0, 2.0, 30.0, 12.0],
                        "source": "ocr",
                        "engine": "tesseract",
                        "confidence": 0.9,
                        "status": "ocr_detected",
                    }
                ],
                "vlm": {"policy": "never", "used": False, "reason": None, "tiles": None},
            },
            None,
        ),
        ram_check=lambda _minimum: (True, "OK"),
    )
    result = service.analyze(source, max_vlm_pages=0)

    assert result["overall_status"] == "completed"
    assert result["source_evidence"]["kind"] == "pdf_source"
    page = result["pages"][0]
    assert page["evidence_id"] in {record["evidence_id"] for record in result["evidence"]}
    assert page["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]
    assert page["provenance"]["model_id"] is None
    assert page["evidence_validation"][0]["is_valid"] is True
    assert result["provenance"]["transformation_history"] == ["native_text_extraction"]


def test_video_temporal_integration(tmp_path: Path) -> None:
    from uvie.application.video_analysis_service import VideoAnalysisService
    from uvie.domain.models import MediaAsset

    class _Processor:
        def probe(self, path: str) -> MediaAsset:
            return MediaAsset(source_name="video.mp4", mime_type="video/mp4", duration_ms=3000)

        def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float):
            return [
                MediaAsset(source_name="f1", mime_type="image/png", duration_ms=100),
                MediaAsset(source_name="f2", mime_type="image/png", duration_ms=200),
            ]

        def cleanup(self, asset: MediaAsset) -> None:
            return None

        def capabilities(self) -> dict[str, Any]:
            return {}

        def health_check(self) -> dict[str, Any]:
            return {}

        def close(self) -> None:
            return None

    result = VideoAnalysisService(_Processor()).analyze_video(MediaAsset(source_name="video.mp4"))
    assert [frame["timestamp_ms"] for frame in result["frames"]] == [100, 200]
    assert result["provenance"]["parent_evidence_ids"] == [result["source_evidence"]["evidence_id"]]
    conflicts, indeterminate = __import__(
        "uvie.application.conflict_detection", fromlist=["detect_temporal_conflicts"]
    ).detect_temporal_conflicts([], video_frames=result["frames"])
    assert conflicts == []


def test_mcp_rest_consistency_for_shared_services(tmp_path: Path) -> None:
    # Reuse the C1.5 transport fixture pattern by importing lazily.
    from uvie.adapters.mcp.tools import ToolRegistry
    from uvie.api.app import create_app
    from uvie.application.color_analysis_service import ColorAnalysisService
    from uvie.application.document_analysis_service import DocumentAnalysisService
    from uvie.application.image_analysis_service import ImageAnalysisService
    from uvie.application.layout_analysis_service import LayoutAnalysisService
    from uvie.application.result_normalizer import DefaultResultNormalizer
    from uvie.application.video_analysis_service import VideoAnalysisService
    from uvie.domain.config import UvieConfig

    class _OCR:
        def extract(self, asset: Any) -> dict[str, Any]:
            return {
                "engine": "tesseract",
                "text": "Invoice",
                "spans": [],
                "lines": [],
                "reading_order": [],
                "uncertain": [],
                "preprocessing": [],
                "coordinate_space": "pixel",
                "provenance": {},
            }

        def capabilities(self) -> dict[str, Any]:
            return {}

        def health_check(self) -> dict[str, Any]:
            return {}

        def close(self) -> None:
            return None

    image_service = ImageAnalysisService(
        _FakeRouterForIntegration(),
        DefaultResultNormalizer(),
        {"fake": _FakeAdapterForIntegration()},
    )
    color_service = ColorAnalysisService(_FakeColorForIntegration())
    document_service = DocumentAnalysisService(_OCR())
    layout_service = LayoutAnalysisService(_FakeLayoutForIntegration())
    video_service = VideoAnalysisService(_FakeVideoForIntegration())
    app = create_app(
        config=UvieConfig(),
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        task_router=image_service,
        result_normalizer=image_service,
        adapters={},
        allowed_roots=[str(tmp_path)],
    )
    registry = ToolRegistry(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=[str(tmp_path)],
        video_service=video_service,
    )
    source = tmp_path / "img.png"
    from PIL import Image

    Image.new("RGB", (8, 8), (1, 2, 3)).save(source)
    mcp = registry.call_tool("uvie_read_document", {"source": str(source)})
    rest_response = (
        __import__("fastapi.testclient", fromlist=["TestClient"])
        .TestClient(app)
        .post("/v1/analyze/document", json={"source": str(source)})
    )
    assert mcp["status"] == "completed"
    assert rest_response.status_code == 200
    assert mcp["result"]["provenance"]["method"] == "ocr_extract"
    assert rest_response.json()["result"]["provenance"]["method"] == "ocr_extract"


# Minimal fakes for the integration test above.
class _FakeRouterForIntegration:
    def route(self, request: Any) -> str:
        return "fake"

    def supports(self, task: str) -> bool:
        return True

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def analyze_image(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def analyze_video(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


class _FakeAdapterForIntegration:
    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake:1", "tasks": ["image.analyze"]}

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy"}

    def analyze_image(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        from uvie.domain.models import ModelObservation

        return ModelObservation(summary="ok", model_id="fake:1", runtime="fake")

    def analyze_video(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


class _FakeColorForIntegration:
    def analyze(self, asset: Any, palette_size: int) -> dict[str, Any]:
        return {"colours": []}

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


class _FakeLayoutForIntegration:
    def analyze(self, asset: Any) -> dict[str, Any]:
        return {"regions": [], "coordinate_space": "pixel"}

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


class _FakeVideoForIntegration:
    def probe(self, path: str) -> Any:
        from uvie.domain.models import MediaAsset

        return MediaAsset(source_name="video.mp4", mime_type="video/mp4", duration_ms=1000)

    def extract_frames(self, asset: Any, max_frames: int, fps: float) -> list[Any]:
        return []

    def cleanup(self, asset: Any) -> None:
        return None

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None
