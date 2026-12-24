"""Phase C1.1: MCP orchestrator wiring and legacy parity tests."""

from __future__ import annotations

import json
import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from PIL import Image, ImageDraw

from uvie.adapters.mcp.server import UvieMCPServer, build_default_server
from uvie.adapters.mcp.tools import ToolRegistry, _map_exception
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.visual_reasoning_service import (
    DefaultVisualReasoningOrchestrator,
    VisualReasoningOrchestrator,
)
from uvie.domain.errors import ADAPTER_UNAVAILABLE, PATH_NOT_ALLOWED
from uvie.domain.models import AnalysisResult, ModelMetadata


class _FakeImageService:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[tuple[Any, Any]] = []
        self.error = error

    def analyze(self, request: Any, asset: Any) -> AnalysisResult:
        self.calls.append((request, asset))
        if self.error is not None:
            raise self.error
        return AnalysisResult(
            request_id=uuid4(),
            api_version="v2",
            summary="A chart with blue bars.",
            findings=[],
            evidence=[],
            measurements={},
            limitations=[],
            model=ModelMetadata(adapter="ollama", model_id="fake-vlm:1", runtime="ollama"),
            timing_ms={"total": 12},
        )


class _FakeColorService:
    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[tuple[Any, int]] = []
        self.error = error

    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        self.calls.append((asset, palette_size))
        if self.error is not None:
            raise self.error
        return {
            "algorithm": "median-cut",
            "colours": [{"hex": "#0000FF", "pixel_share": 0.25}],
        }


class _FakeDocumentService:
    def __init__(self, confidence: float | None = 0.9, error: Exception | None = None) -> None:
        self.calls: list[Any] = []
        self.confidence = confidence
        self.error = error

    def read_document(self, asset: Any) -> dict[str, Any]:
        self.calls.append(asset)
        if self.error is not None:
            raise self.error
        return {
            "engine": "tesseract",
            "text": "hello world",
            "spans": [
                {
                    "text": "hello world",
                    "bbox": {"x_min": 1.0, "y_min": 2.0, "x_max": 30.0, "y_max": 12.0},
                    "confidence": self.confidence,
                }
            ],
        }


class _FakeLayoutService:
    """Deterministic real OpenCV layout service so parity tests compare like for like."""

    def __init__(self) -> None:
        self.calls: list[Any] = []

    def analyze_layout(self, asset: Any) -> dict[str, Any]:
        from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

        self.calls.append(asset)
        return OpenCVLayoutAnalyzer().analyze(asset)


class _FakeVideoService:
    def analyze_video(self, asset: Any, max_frames: int = 12, fps: float = 1.0) -> dict[str, Any]:
        return {"sampling": {"frame_count": 0}, "frames": [], "limitations": []}


class _CountingOrchestrator:
    """Minimal orchestrator double that records delegation and returns a fixed payload."""

    def __init__(
        self, payload: dict[str, Any] | None = None, error: Exception | None = None
    ) -> None:
        self.reason_calls: list[Any] = []
        self.perception_calls: list[dict[str, Any]] = []
        self.payload = payload
        self.error = error

    def reason(
        self, question: str, asset: Any, capabilities: list[str] | None = None
    ) -> dict[str, Any]:
        self.reason_calls.append((question, asset, capabilities))
        if self.error is not None:
            raise self.error
        return self.payload or {"status": "completed", "answer": "ok"}

    def reason_perception(
        self,
        asset: Any,
        question: str | None,
        options: dict[str, Any] | None = None,
        *,
        run_ocr: bool = True,
        vlm_policy: str = "always",
        max_tiles: int = 8,
        vlm_reason: str | None = None,
        tiles: bool = False,
        deadline: float | None = None,
    ) -> tuple[dict[str, Any], Any]:
        self.perception_calls.append(
            {
                "asset": asset,
                "question": question,
                "options": options,
                "run_ocr": run_ocr,
                "vlm_policy": vlm_policy,
                "max_tiles": max_tiles,
                "vlm_reason": vlm_reason,
                "tiles": tiles,
                "deadline": deadline,
            }
        )
        if self.error is not None:
            raise self.error
        if self.payload is not None:
            return self.payload["perception"], self.payload.get("legacy_result")
        return {"schema_version": "2.0", "status": "completed", "claims": []}, None


def _image(path: Any, width: int = 300, height: int = 200) -> Any:
    img = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 120, 90], fill=(0, 0, 255))
    img.save(path)
    return path


def _services() -> tuple[
    _FakeImageService, _FakeColorService, _FakeDocumentService, _FakeLayoutService
]:
    return (
        _FakeImageService(),
        _FakeColorService(),
        _FakeDocumentService(),
        _FakeLayoutService(),
    )


def _orchestrator_from_services(
    image_service: _FakeImageService,
    color_service: _FakeColorService,
    document_service: _FakeDocumentService,
    layout_service: _FakeLayoutService,
) -> DefaultVisualReasoningOrchestrator:
    return DefaultVisualReasoningOrchestrator(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=_FakeVideoService(),  # type: ignore[arg-type]
    )


def _registry(
    root: Any,
    services: tuple[_FakeImageService, _FakeColorService, _FakeDocumentService, _FakeLayoutService],
    orchestrator: VisualReasoningOrchestrator | None = None,
) -> ToolRegistry:
    image_service, color_service, document_service, _layout = services
    return ToolRegistry(
        image_service=image_service,  # type: ignore[arg-type]
        color_service=color_service,  # type: ignore[arg-type]
        document_service=document_service,  # type: ignore[arg-type]
        allowed_roots=[str(root)],
        orchestrator=orchestrator,
    )


# ---- Dependency construction ------------------------------------------------


def test_build_default_server_constructs_single_shared_orchestrator() -> None:
    server = build_default_server()
    orchestrator = server._orchestrator
    assert isinstance(orchestrator, DefaultVisualReasoningOrchestrator)
    assert server._registry._orchestrator is orchestrator
    assert orchestrator._image_service is server._registry._image_service
    assert orchestrator._color_service is server._registry._color_service
    assert orchestrator._document_service is server._registry._document_service
    assert orchestrator._video_service is server._registry._video_service
    assert isinstance(orchestrator._layout_service, LayoutAnalysisService)


def test_uvie_mcp_server_injects_orchestrator_into_registry() -> None:
    image_service, color_service, document_service, _ = _services()
    orchestrator = _CountingOrchestrator()
    server = UvieMCPServer(
        image_service=image_service,  # type: ignore[arg-type]
        color_service=color_service,  # type: ignore[arg-type]
        document_service=document_service,  # type: ignore[arg-type]
        allowed_roots=["/allowed"],
        orchestrator=orchestrator,
    )
    assert server._orchestrator is orchestrator
    assert server._registry._orchestrator is orchestrator


# ---- MCP delegation --------------------------------------------------------


def test_analyze_image_delegates_to_injected_orchestrator(tmp_path) -> None:
    services = _services()
    orchestrator = _CountingOrchestrator()
    registry = _registry(tmp_path, services, orchestrator)
    source = _image(tmp_path / "img.png")

    result = registry.call_tool(
        "uvie_analyze_image",
        {"source": str(source), "question": "Describe it.", "detail": "high"},
    )

    assert result["status"] == "completed"
    assert len(orchestrator.perception_calls) == 1
    call = orchestrator.perception_calls[0]
    assert call["question"] == "Describe it."
    assert call["options"] == {"detail": "high", "include_colors": False}
    assert services[0].calls == []


def test_perceive_delegates_to_injected_orchestrator(tmp_path) -> None:
    services = _services()
    orchestrator = _CountingOrchestrator()
    registry = _registry(tmp_path, services, orchestrator)
    source = _image(tmp_path / "img.png")

    result = registry.call_tool("uvie_perceive", {"source": str(source)})

    assert result["status"] == "completed"
    assert len(orchestrator.perception_calls) == 1
    assert orchestrator.perception_calls[0]["vlm_policy"] == "always"
    assert services[0].calls == []


def test_legacy_fallback_when_orchestrator_is_none(tmp_path) -> None:
    services = _services()
    registry = _registry(tmp_path, services, None)
    source = _image(tmp_path / "img.png")

    result = registry.call_tool("uvie_analyze_image", {"source": str(source)})

    assert result["status"] == "completed"
    assert result["result"]["summary"] == "A chart with blue bars."
    assert len(services[0].calls) == 1


# ---- Parity ----------------------------------------------------------------


_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def _normalize(obj: Any, key: str = "") -> Any:
    """Normalize per-run UUIDs and wall-clock timings before parity comparison."""
    if key in ("timing_ms", "inference_ms", "total_ms"):
        return "<TIMING>"
    if isinstance(obj, dict):
        return {k: _normalize(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize(v) for v in obj]
    if isinstance(obj, str):
        return _UUID_RE.sub("<UUID>", obj)
    return obj


@pytest.mark.parametrize("tool_name,args", [("uvie_analyze_image", {}), ("uvie_perceive", {})])
def test_orchestrator_backed_output_matches_legacy_parity(tmp_path, tool_name, args) -> None:
    source = _image(tmp_path / "img.png")
    legacy_services = _services()
    orch_services = _services()
    legacy_registry = _registry(tmp_path, legacy_services, None)
    orch_registry = _registry(
        tmp_path,
        orch_services,
        _orchestrator_from_services(*orch_services),
    )

    legacy_result = legacy_registry.call_tool(tool_name, {"source": str(source), **args})
    orch_result = orch_registry.call_tool(tool_name, {"source": str(source), **args})

    assert legacy_result["status"] == orch_result["status"] == "completed"
    assert _normalize(orch_result) == _normalize(legacy_result)


def test_tiled_analyze_image_parity(tmp_path) -> None:
    source = _image(tmp_path / "large.png", 1600, 1200)
    legacy_services = _services()
    orch_services = _services()
    legacy_registry = _registry(tmp_path, legacy_services, None)
    orch_registry = _registry(
        tmp_path,
        orch_services,
        _orchestrator_from_services(*orch_services),
    )

    args = {"source": str(source), "tiles": True}
    legacy_result = legacy_registry.call_tool("uvie_analyze_image", args)
    orch_result = orch_registry.call_tool("uvie_analyze_image", args)

    assert legacy_result["status"] == orch_result["status"] == "completed"
    assert _normalize(orch_result) == _normalize(legacy_result)


# ---- Compatibility and serialization ---------------------------------------


def test_tool_names_and_input_schemas_unchanged() -> None:
    services = _services()
    registry = _registry("/allowed", services, _CountingOrchestrator())
    tools = registry.list_tools()
    assert len(tools) == 11
    assert {t["name"] for t in tools} == {
        "uvie_analyze_image",
        "uvie_extract_colors",
        "uvie_read_document",
        "uvie_analyze_video",
        "uvie_visual_question",
        "uvie_analyze_layout",
        "uvie_compare_images",
        "uvie_perceive",
        "uvie_audit_document",
        "uvie_tile_image",
        "uvie_analyze_pdf",
    }
    for tool in tools:
        assert tool["inputSchema"]["type"] == "object"
        assert "required" in tool["inputSchema"]


def test_serialization_of_domain_objects_through_mcp_mechanism(tmp_path) -> None:
    services = _services()
    orchestrator = _orchestrator_from_services(*services)
    registry = _registry(tmp_path, services, orchestrator)
    source = _image(tmp_path / "img.png")

    result = registry.call_tool("uvie_analyze_image", {"source": str(source)})
    text = json.dumps(result, ensure_ascii=False, default=str)
    decoded = json.loads(text)

    assert decoded["status"] == "completed"
    assert decoded["result"]["summary"] == "A chart with blue bars."
    assert decoded["result"]["model"]["model_id"] == "fake-vlm:1"
    assert UUID(str(decoded["result"]["request_id"]))
    assert decoded["result"]["perception"]["graph"] is not None


def test_phase_b_error_evidence_excluded_from_fusion(tmp_path) -> None:
    # Confidence out of [0, 1] triggers an ERROR-level validation violation on
    # the OCR TextBlock, so it must be excluded from fusion while perception
    # retains the raw text block (no loss of partial evidence).
    image_service, color_service, document_service, layout_service = _services()
    document_service.confidence = 1.5  # type: ignore[attr-defined]
    orchestrator = _orchestrator_from_services(
        image_service, color_service, document_service, layout_service
    )
    registry = _registry(
        tmp_path, (image_service, color_service, document_service, layout_service), orchestrator
    )
    source = _image(tmp_path / "img.png")

    invalid = registry.call_tool("uvie_perceive", {"source": str(source)})

    document_service.confidence = 0.9  # type: ignore[attr-defined]
    valid = registry.call_tool("uvie_perceive", {"source": str(source)})

    assert len(invalid["result"]["fusion"]["ocr_detected"]) == 0
    assert len(valid["result"]["fusion"]["ocr_detected"]) == 1
    assert len(invalid["result"]["text_blocks"]) == 1


# ---- Failure handling ------------------------------------------------------


def test_invalid_path_rejected_before_orchestrator_call(tmp_path) -> None:
    services = _services()
    orchestrator = _CountingOrchestrator()
    registry = _registry(tmp_path / "allowed", services, orchestrator)
    outside = _image(tmp_path / "outside.png")

    result = registry.call_tool("uvie_analyze_image", {"source": str(outside)})

    assert result["status"] == "error"
    assert result["error"]["code"] == PATH_NOT_ALLOWED.code
    assert orchestrator.perception_calls == []


@pytest.mark.parametrize(
    "error,expected_code,retryable",
    [
        (ValueError("bad policy"), "INVALID_ARGUMENT", False),
        (
            type(
                "AdapterUnavailableError",
                (RuntimeError,),
                {
                    "code": ADAPTER_UNAVAILABLE.code,
                    "message": "down",
                    "retryable": True,
                    "__module__": "test",
                    "__qualname__": "AdapterUnavailableError",
                },
            )(),
            ADAPTER_UNAVAILABLE.code,
            True,
        ),
        (RuntimeError("internal secret path C:/private"), "INTERNAL_ERROR", False),
    ],
)
def test_orchestrator_exceptions_are_mapped_safely(
    tmp_path, error, expected_code, retryable
) -> None:
    services = _services()
    registry = _registry(tmp_path, services, _CountingOrchestrator(error=error))
    source = _image(tmp_path / "img.png")

    result = registry.call_tool("uvie_perceive", {"source": str(source)})

    assert result["status"] == "error"
    assert result["error"]["code"] == expected_code
    assert result["error"]["retryable"] is retryable
    assert "C:/private" not in json.dumps(result)


def test_partial_results_preserve_valid_evidence(tmp_path) -> None:
    image_service, color_service, document_service, layout_service = _services()
    color_service.error = RuntimeError("colour failed")  # type: ignore[attr-defined]
    orchestrator = _orchestrator_from_services(
        image_service, color_service, document_service, layout_service
    )
    registry = _registry(
        tmp_path, (image_service, color_service, document_service, layout_service), orchestrator
    )
    source = _image(tmp_path / "img.png")

    result = registry.call_tool("uvie_analyze_image", {"source": str(source)})

    assert result["status"] == "completed"
    res = result["result"]
    assert res["summary"] == "A chart with blue bars."
    assert res["perception"]["text_blocks"][0]["text"] == "hello world"
    assert res["perception"]["claims"][0]["statement"] == "A chart with blue bars."
    measurements = {m["name"] for m in res["perception"]["measurements"]}
    assert "colors" not in measurements
    assert "layout" in measurements


def test_invalid_vlm_policy_raises_value_error(tmp_path) -> None:
    services = _services()
    orchestrator = _orchestrator_from_services(*services)
    source = _image(tmp_path / "img.png")
    with pytest.raises(ValueError, match="Unsupported vlm_policy"):
        orchestrator.reason_perception(
            source,  # type: ignore[arg-type]
            None,
            vlm_policy="bogus",
        )


def test_pdf_perception_calls_route_through_orchestrator(tmp_path, monkeypatch) -> None:
    import pymupdf

    services = _services()
    orchestrator = _orchestrator_from_services(*services)
    registry = _registry(tmp_path, services, orchestrator)
    source = _image(tmp_path / "chart.png")
    pdf = tmp_path / "doc.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, filename=str(source))
    doc.save(str(pdf))
    doc.close()

    def _forbid_legacy(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("legacy pipeline must not run when orchestrator is injected")

    monkeypatch.setattr(registry, "_legacy_run_unified_pipeline", _forbid_legacy)
    result = registry.call_tool("uvie_analyze_pdf", {"source": str(pdf), "max_pages": 1})

    assert result["status"] == "completed"
    assert len(orchestrator._image_service.calls) >= 1


def test_error_mapping_helper_unchanged() -> None:
    assert _map_exception(ValueError("bad"))["error"]["code"] == "INVALID_ARGUMENT"
    assert _map_exception(RuntimeError("boom"))["error"]["code"] == "INTERNAL_ERROR"
