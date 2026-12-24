"""C1.5 integration tests for PDF dependency injection and MCP/REST boundaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
import pytest
from PIL import Image

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.api.app import create_app
from uvie.application.default_dependencies import build_default_dependencies
from uvie.application.pdf_analysis_service import PdfAnalysisError, PDFAnalysisService
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.config import UvieConfig
from uvie.domain.models import AnalysisResult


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
    Image.new("RGB", (80, 100), (30, 120, 200)).save(image_path)
    doc = pymupdf.open()
    page = doc.new_page(width=240, height=320)
    page.insert_image(page.rect, filename=str(image_path))
    doc.save(str(path))
    doc.close()
    return path


class _ImageService:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    def analyze(self, request: Any, asset: Any, **kwargs: Any) -> AnalysisResult:
        self.calls.append(asset)
        return AnalysisResult(summary="model observation")


class _ColorService:
    def analyze_colors(self, asset: Any, palette_size: int = 8, **kwargs: Any) -> dict[str, Any]:
        return {"colours": []}


class _DocumentService:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    def read_document(self, asset: Any, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(asset)
        return {
            "engine": "tesseract",
            "text": "ocr text",
            "spans": [{"text": "ocr text", "box": [0, 0, 10, 5], "confidence": 90}],
            "lines": [],
            "reading_order": [],
            "uncertain": [],
            "preprocessing": [],
            "coordinate_space": "pixel",
            "provenance": {},
        }


class _LayoutService:
    def analyze_layout(self, asset: Any, **kwargs: Any) -> dict[str, Any]:
        return {"regions": [], "coordinate_space": "pixel"}


class _VideoService:
    def analyze_video(self, asset: Any, **kwargs: Any) -> dict[str, Any]:
        return {"frames": [], "limitations": []}


class _PerceptionSpy:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, asset: Any, question: str | None, options: Any = None, **kwargs: Any):
        self.calls.append({"asset": asset, "question": question, "kwargs": kwargs})
        return (
            {
                "schema_version": "2.0",
                "text_blocks": [],
                "claims": [],
                "fusion": {"measured": [], "ocr_detected": [], "model_inferred": []},
                "vlm": {"policy": "never", "used": False, "reason": None, "tiles": None},
            },
            None,
        )


def _registry(root: Path, **kwargs: Any) -> ToolRegistry:
    kwargs.setdefault("image_service", _ImageService())
    kwargs.setdefault("color_service", _ColorService())
    kwargs.setdefault("document_service", _DocumentService())
    return ToolRegistry(allowed_roots=[str(root)], **kwargs)


def test_default_dependencies_register_one_pdf_service_on_canonical_orchestrator() -> None:
    config = UvieConfig()
    deps = build_default_dependencies(config)

    assert isinstance(deps.pdf_service, PDFAnalysisService)
    assert deps.pdf_service._page_perception.__self__ is deps.orchestrator
    assert (
        deps.pdf_service._page_perception.__func__ is deps.orchestrator.reason_perception.__func__
    )
    assert deps.pdf_service._max_file_bytes == config.security.max_file_size_mb * 1024 * 1024
    assert deps.pdf_service._max_raster_pixels == config.security.max_pixels


def test_mcp_delegates_to_injected_pdf_application_service(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "delegate.pdf")

    class _PDFService:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def analyze(self, source: Any, **kwargs: Any) -> dict[str, Any]:
            self.calls.append({"source": source, "kwargs": kwargs})
            return {"page_count": 1, "pages": [], "overall_status": "completed"}

    service = _PDFService()
    registry = _registry(tmp_path, pdf_service=service)
    response = registry.call_tool(
        "uvie_analyze_pdf", {"source": str(source), "max_pages": 1, "max_vlm_pages": 0}
    )

    assert response == {
        "status": "completed",
        "result": {"page_count": 1, "pages": [], "overall_status": "completed"},
    }
    assert len(service.calls) == 1
    assert service.calls[0]["source"] == source
    assert service.calls[0]["kwargs"]["max_pages"] == 1


def test_pdf_perception_uses_injected_service_not_legacy_pipeline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _scanned_pdf(tmp_path / "canonical.pdf")
    spy = _PerceptionSpy()
    service = PDFAnalysisService(spy, ram_check=lambda _minimum: (True, "OK"))
    registry = _registry(tmp_path, pdf_service=service)
    monkeypatch.setattr(
        registry,
        "_legacy_run_unified_pipeline",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("legacy pipeline must not run for injected PDF service")
        ),
    )

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(source), "max_vlm_pages": 0})

    assert response["status"] == "completed"
    assert len(spy.calls) == 1
    assert spy.calls[0]["kwargs"]["vlm_policy"] == "never"
    assert "provenance" not in response["result"]["pages"][0]["perception"]


def test_legacy_pdf_fallback_is_preserved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = _scanned_pdf(tmp_path / "fallback.pdf")
    registry = _registry(tmp_path)
    original = registry._legacy_run_unified_pipeline
    calls: list[Any] = []

    def _spy(*args: Any, **kwargs: Any):
        calls.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(registry, "_legacy_run_unified_pipeline", _spy)
    response = registry.call_tool("uvie_analyze_pdf", {"source": str(source), "max_vlm_pages": 0})

    assert response["status"] == "completed"
    assert len(calls) == 1


def test_document_analysis_is_reused_not_duplicated(tmp_path: Path) -> None:
    source = _scanned_pdf(tmp_path / "ocr.pdf")
    image = _ImageService()
    document = _DocumentService()
    orchestrator = DefaultVisualReasoningOrchestrator(
        image_service=image,
        color_service=_ColorService(),
        document_service=document,
        layout_service=_LayoutService(),
        video_service=_VideoService(),
    )
    service = PDFAnalysisService(
        orchestrator.reason_perception, ram_check=lambda _minimum: (True, "OK")
    )
    registry = _registry(
        tmp_path,
        image_service=image,
        document_service=document,
        orchestrator=orchestrator,
        pdf_service=service,
    )

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(source), "max_vlm_pages": 0})

    assert response["status"] == "completed"
    assert len(document.calls) == 1
    assert image.calls == []
    page = response["result"]["pages"][0]
    assert page["text_blocks"][0]["text"] == "ocr text"
    assert "fusion" in page["perception"]


def test_partial_evidence_survives_mcp_resource_limit(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "partial.pdf", pages=2)
    service = PDFAnalysisService(
        _PerceptionSpy(),
        ram_check=lambda _minimum: (True, "OK"),
        max_raster_pixels=1,
    )
    registry = _registry(tmp_path, pdf_service=service)

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(source), "max_pages": 1})

    result = response["result"]
    assert result["overall_status"] == "partial"
    assert result["pages"][0]["status"] == "completed"
    assert result["pages"][0]["evidence"]
    assert result["source_evidence"]["kind"] == "pdf_source"


def test_pdf_errors_map_to_existing_mcp_taxonomy(tmp_path: Path) -> None:
    source = _digital_pdf(tmp_path / "errors.pdf")

    class _FailingPDFService:
        def analyze(self, source: Any, **kwargs: Any) -> dict[str, Any]:
            raise PdfAnalysisError("PDF_PARSE_FAILED", "The PDF could not be parsed.", True)

    response = _registry(tmp_path, pdf_service=_FailingPDFService()).call_tool(
        "uvie_analyze_pdf", {"source": str(source)}
    )
    assert response == {
        "status": "error",
        "error": {
            "code": "PDF_PARSE_FAILED",
            "message": "The PDF could not be parsed.",
            "retryable": True,
        },
    }

    missing = _registry(tmp_path).call_tool(
        "uvie_analyze_pdf", {"source": str(tmp_path / "missing.pdf")}
    )
    assert missing["status"] == "error"
    assert missing["error"]["code"] == "FILE_NOT_FOUND"
    assert str(tmp_path) not in missing["error"]["message"]


def test_ram_failure_cleans_workspace_and_preserves_error_contract(tmp_path: Path) -> None:
    root = tmp_path / "work"
    source = _scanned_pdf(tmp_path / "ram.pdf")
    service = PDFAnalysisService(
        _PerceptionSpy(),
        ram_check=lambda _minimum: (False, "CRITICAL: only 900 MB free"),
        temp_root=root,
    )
    response = _registry(tmp_path, pdf_service=service).call_tool(
        "uvie_analyze_pdf", {"source": str(source)}
    )

    assert response["status"] == "error"
    assert response["error"]["code"] == "RAM_INSUFFICIENT"
    assert response["error"]["retryable"] is True
    assert not root.exists() or list(root.iterdir()) == []


def test_rest_routes_unchanged_and_pdf_service_shared_with_mcp_registry(tmp_path: Path) -> None:
    config = UvieConfig()
    deps = build_default_dependencies(config)
    app = create_app(
        config=config,
        image_service=deps.image_service,
        color_service=deps.color_service,
        document_service=deps.document_service,
        layout_service=deps.layout_service,
        video_service=deps.video_service,
        task_router=deps.task_router,
        result_normalizer=deps.result_normalizer,
        adapters=deps.adapters,
        allowed_roots=[str(tmp_path)],
        orchestrator=deps.orchestrator,
        pdf_service=deps.pdf_service,
    )

    paths = set(app.openapi()["paths"])
    assert paths == {
        "/v1/health",
        "/v1/analyze/image",
        "/v1/analyze/colors",
        "/v1/analyze/document",
        "/v1/analyze/layout",
        "/v1/analyze/video",
        "/v1/perceive",
        "/v1/analyze/visual_question",
    }
    assert "/v1/analyze/pdf" not in paths
    assert app.state.pdf_service is deps.pdf_service
    assert app.state.tool_registry._pdf_service is deps.pdf_service
