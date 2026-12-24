"""Phase C1.2: REST orchestrator wiring, endpoints, errors and compatibility."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from pydantic import BaseModel

from uvie.adapters.mcp.server import build_default_server
from uvie.adapters.mcp.tools import ToolRegistry
from uvie.api import PerceiveRequest, VisualQuestionRequest
from uvie.api.app import create_app, create_default_app
from uvie.application.default_dependencies import build_default_dependencies
from uvie.application.image_analysis_service import (
    AdapterUnavailableError,
    ModelNotConfiguredError,
)
from uvie.application.routing import PolicyTaskRouter
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.config import UvieConfig
from uvie.domain.errors import MODEL_TIMEOUT
from uvie.domain.models import AnalysisResult, ModelMetadata
from uvie.media.validator import MediaValidationError
from uvie.security.path_validator import PathSecurityError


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
    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        return {"algorithm": "median-cut", "colours": [{"hex": "#0000FF", "pixel_share": 0.25}]}


class _FakeDocumentService:
    def __init__(self, confidence: float | None = 0.9, error: Exception | None = None) -> None:
        self.confidence = confidence
        self.error = error

    def read_document(self, asset: Any) -> dict[str, Any]:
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
    def analyze_layout(self, asset: Any) -> dict[str, Any]:
        from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

        return OpenCVLayoutAnalyzer().analyze(asset)


class _FakeVideoService:
    def analyze_video(self, asset: Any, max_frames: int = 12, fps: float = 1.0) -> dict[str, Any]:
        return {
            "status": "completed",
            "sampling": {"frame_count": 0},
            "frames": [],
            "limitations": [],
        }


class _FakeOrchestrator:
    """Orchestrator double recording delegation and returning configurable payloads."""

    def __init__(
        self,
        *,
        reason_payload: dict[str, Any] | None = None,
        perception_payload: dict[str, Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.reason_calls: list[dict[str, Any]] = []
        self.perception_calls: list[dict[str, Any]] = []
        self.reason_payload = reason_payload or {
            "status": "completed",
            "question": "What is shown?",
            "answer": "A blue rectangle.",
            "measured_facts": [{"fact": "Dominant colour is #0000FF", "source": "color_analyzer"}],
            "extracted_text": [{"text": "hello world", "source": "ocr_adapter"}],
            "model_interpretation": "A chart with blue bars.",
            "evidence": [{"source": "vlm_adapter", "type": "finding", "confidence": 0.9}],
            "eligible_evidence_count": 1,
            "excluded_evidence_count": 0,
            "validation_results": [{"evidence_id": "e1", "is_valid": True, "is_eligible": True}],
            "fusion": {"measured": [], "ocr_detected": [], "model_inferred": []},
            "limitations": [],
            "capabilities_used": ["image.analyze"],
        }
        self.perception_payload = perception_payload or {
            "schema_version": "2.0",
            "job_id": str(uuid4()),
            "input": {"name": "img.png", "type": "image", "sha256": "abc123"},
            "page": {"page_number": 1, "width": 300, "height": 200, "coordinate_space": "pixel"},
            "regions": [],
            "text_blocks": [],
            "objects": [],
            "measurements": [],
            "relationships": [],
            "claims": [],
            "issues": [],
            "fusion": None,
            "graph": None,
            "engines": [{"name": "uvie", "status": "completed"}],
            "vlm": {"policy": "always", "used": False, "reason": "test", "tiles": None},
            "status": "completed",
        }
        self.error = error

    def reason(
        self, question: str, asset: Any, capabilities: list[str] | None = None
    ) -> dict[str, Any]:
        self.reason_calls.append(
            {"question": question, "asset": asset, "capabilities": capabilities}
        )
        if self.error is not None:
            raise self.error
        return self.reason_payload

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
            {"asset": asset, "question": question, "options": options, "run_ocr": run_ocr}
        )
        if self.error is not None:
            raise self.error
        return self.perception_payload, None


def _image(path: Path, width: int = 300, height: int = 200) -> Path:
    img = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 120, 90], fill=(0, 0, 255))
    img.save(path)
    return path


def _real_orchestrator(
    image_service: _FakeImageService | None = None,
    document_service: _FakeDocumentService | None = None,
) -> DefaultVisualReasoningOrchestrator:
    return DefaultVisualReasoningOrchestrator(
        image_service=image_service or _FakeImageService(),
        color_service=_FakeColorService(),
        document_service=document_service or _FakeDocumentService(),
        layout_service=_FakeLayoutService(),
        video_service=_FakeVideoService(),
    )


def _client(
    tmp_path: Path,
    *,
    orchestrator: Any = None,
    image_service: Any = None,
) -> tuple[TestClient, FastAPI]:
    img_service = image_service or _FakeImageService()
    color_service = _FakeColorService()
    document_service = _FakeDocumentService()
    layout_service = _FakeLayoutService()
    video_service = _FakeVideoService()
    app = create_app(
        config=UvieConfig(),
        image_service=img_service,  # type: ignore[arg-type]
        color_service=color_service,  # type: ignore[arg-type]
        document_service=document_service,  # type: ignore[arg-type]
        layout_service=layout_service,  # type: ignore[arg-type]
        video_service=video_service,  # type: ignore[arg-type]
        task_router=img_service,  # type: ignore[arg-type]
        result_normalizer=img_service,  # type: ignore[arg-type]
        adapters={},
        allowed_roots=[str(tmp_path)],
        orchestrator=orchestrator,
    )
    return TestClient(app), app


# ---- A. Application construction and injection ------------------------------


def test_create_default_app_uses_policy_router_and_one_orchestrator() -> None:
    app = create_default_app(UvieConfig())
    assert isinstance(app.state.task_router, PolicyTaskRouter)
    orchestrator = app.state.orchestrator
    assert isinstance(orchestrator, DefaultVisualReasoningOrchestrator)
    assert app.state.tool_registry._orchestrator is orchestrator
    assert orchestrator._image_service is app.state.image_service
    assert orchestrator._color_service is app.state.color_service
    assert orchestrator._document_service is app.state.document_service
    assert orchestrator._layout_service is app.state.layout_service
    assert orchestrator._video_service is app.state.video_service
    assert app.state.task_router.supports("image.analyze")
    assert app.state.task_router.supports("visual_question")


def test_create_app_injects_orchestrator_into_routes_and_registry(tmp_path) -> None:
    orch = _FakeOrchestrator()
    _, app = _client(tmp_path, orchestrator=orch)
    assert app.state.orchestrator is orch
    assert app.state.tool_registry._orchestrator is orch


def test_shared_dependency_builder_matches_mcp_and_rest() -> None:
    config = UvieConfig()
    deps = build_default_dependencies(config)
    mcp = build_default_server()
    assert isinstance(deps.orchestrator, DefaultVisualReasoningOrchestrator)
    assert isinstance(mcp._orchestrator, DefaultVisualReasoningOrchestrator)
    assert deps.task_router.supports("visual_question")
    assert isinstance(mcp._registry._orchestrator, DefaultVisualReasoningOrchestrator)
    assert deps.orchestrator._image_service is not mcp._registry._image_service


def test_new_request_schemas() -> None:
    perceive = PerceiveRequest(source="C:/local/image.png")
    assert perceive.source == "C:/local/image.png"
    assert perceive.question is None
    question = VisualQuestionRequest(source="C:/local/image.png", question="What is shown?")
    assert question.question == "What is shown?"


# ---- B. POST /v1/perceive ---------------------------------------------------


def test_perceive_valid_delegates_and_returns_typed_contract(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator()
    client, _ = _client(tmp_path, orchestrator=orch)

    response = client.post("/v1/perceive", json={"source": str(source), "question": "Describe it."})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["schema_version"] == "2.0"
    for key in (
        "job_id",
        "regions",
        "text_blocks",
        "measurements",
        "relationships",
        "claims",
        "issues",
        "fusion",
        "graph",
        "engines",
        "vlm",
        "status",
    ):
        assert key in body["result"]
    assert len(orch.perception_calls) == 1
    assert orch.perception_calls[0]["question"] == "Describe it."
    assert orch.reason_calls == []


def test_perceive_invalid_request_returns_422(tmp_path) -> None:
    orch = _FakeOrchestrator()
    client, _ = _client(tmp_path, orchestrator=orch)
    assert client.post("/v1/perceive", json={}).status_code == 422
    assert client.post("/v1/perceive", json={"source": 123}).status_code == 422
    assert orch.perception_calls == []


def test_perceive_real_orchestrator_partial_result_and_validation_warning(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    color_error = RuntimeError("colour analyzer unavailable")
    document = _FakeDocumentService(confidence=1.5)  # ERROR-level OCR evidence
    orchestrator = DefaultVisualReasoningOrchestrator(
        image_service=_FakeImageService(),
        color_service=_FakeColorService(),
        document_service=document,
        layout_service=_FakeLayoutService(),
        video_service=_FakeVideoService(),
    )
    # Simulate one capability failing while other evidence remains valid.
    orchestrator._color_service = color_error  # type: ignore[assignment]
    client, _ = _client(tmp_path, orchestrator=orchestrator)

    response = client.post("/v1/perceive", json={"source": str(source)})

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["status"] == "completed"
    assert len(result["text_blocks"]) == 1
    assert result["fusion"] is not None
    assert len(result["fusion"]["ocr_detected"]) == 0  # ERROR evidence excluded
    assert "colors" not in {m["name"] for m in result["measurements"]}
    assert "layout" in {m["name"] for m in result["measurements"]}


def test_perceive_orchestrator_exception_mapped(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator(error=AdapterUnavailableError("ollama", "connection refused"))
    client, _ = _client(tmp_path, orchestrator=orch)
    response = client.post("/v1/perceive", json={"source": str(source)})
    assert response.status_code == 503
    assert response.json()["detail"] == {
        "code": "ADAPTER_UNAVAILABLE",
        "message": "The configured adapter is not available.",
        "retryable": True,
    }


def test_perceive_without_orchestrator_returns_explicit_503(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    client, _ = _client(tmp_path, orchestrator=None)
    response = client.post("/v1/perceive", json={"source": str(source)})
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "ADAPTER_UNAVAILABLE"


# ---- C. POST /v1/analyze/visual_question ------------------------------------


def test_visual_question_valid_delegates_to_reason(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator()
    client, _ = _client(tmp_path, orchestrator=orch)

    response = client.post(
        "/v1/analyze/visual_question",
        json={"source": str(source), "question": "What is shown?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["answer"] == "A blue rectangle."
    assert body["result"]["validation_results"][0]["is_eligible"] is True
    assert "fusion" in body["result"]
    assert len(orch.reason_calls) == 1
    assert orch.reason_calls[0]["question"] == "What is shown?"
    assert orch.perception_calls == []


def test_visual_question_invalid_question_or_asset(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator()
    client, _ = _client(tmp_path, orchestrator=orch)

    assert (
        client.post("/v1/analyze/visual_question", json={"source": str(source)}).status_code == 422
    )
    assert (
        client.post(
            "/v1/analyze/visual_question", json={"source": str(source), "question": "   "}
        ).status_code
        == 200  # non-empty whitespace passes schema; sanitizer handles it
    )
    assert (
        client.post(
            "/v1/analyze/visual_question", json={"source": str(source), "question": ""}
        ).status_code
        == 422
    )
    assert orch.reason_calls[0]["question"] == "   "


def test_visual_question_real_orchestrator_partial_result(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orchestrator = _real_orchestrator(
        image_service=_FakeImageService(error=RuntimeError("vlm down"))
    )
    client, _ = _client(tmp_path, orchestrator=orchestrator)

    response = client.post(
        "/v1/analyze/visual_question",
        json={"source": str(source), "question": "Describe the image."},
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["status"] == "completed"
    assert result["model_interpretation"] is None
    assert result["fusion"] is not None
    assert any("VLM analysis unavailable" in x for x in result["limitations"])


def test_visual_question_validation_and_fusion_failures_preserved(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    payload = {
        "status": "completed",
        "question": "Describe it.",
        "answer": "Partial evidence only.",
        "measured_facts": [],
        "extracted_text": [],
        "model_interpretation": None,
        "evidence": [],
        "eligible_evidence_count": 0,
        "excluded_evidence_count": 1,
        "validation_results": [
            {"evidence_id": "e1", "is_valid": False, "is_eligible": False, "violations": 1}
        ],
        "fusion": None,
        "limitations": [
            "Evidence validation unavailable: schema",
            "Evidence fusion unavailable: k",
        ],
        "capabilities_used": ["image.analyze"],
    }
    orch = _FakeOrchestrator(reason_payload=payload)
    client, _ = _client(tmp_path, orchestrator=orch)
    response = client.post(
        "/v1/analyze/visual_question",
        json={"source": str(source), "question": "Describe it."},
    )
    assert response.status_code == 200
    body = response.json()["result"]
    assert body["fusion"] is None
    assert body["excluded_evidence_count"] == 1
    assert len(body["limitations"]) == 2


# ---- D. Existing REST routes and MCP parity ---------------------------------


def test_all_registered_routes_and_existing_shapes_unchanged(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator()
    client, app = _client(tmp_path, orchestrator=orch)

    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/v1/health",
        "/v1/analyze/image",
        "/v1/analyze/colors",
        "/v1/analyze/document",
        "/v1/analyze/layout",
        "/v1/analyze/video",
        "/v1/perceive",
        "/v1/analyze/visual_question",
    }
    assert set(paths["/v1/health"]) == {"get"}
    for endpoint in (
        "/v1/analyze/image",
        "/v1/analyze/colors",
        "/v1/analyze/document",
        "/v1/analyze/layout",
        "/v1/analyze/video",
        "/v1/perceive",
        "/v1/analyze/visual_question",
    ):
        assert set(paths[endpoint]) == {"post"}

    assert client.get("/v1/health").json() == {"status": "healthy", "service": "uvie"}
    body = client.post("/v1/analyze/image", json={"source": str(source)}).json()
    assert set(body) == {"status", "result"}
    assert set(body["result"]) == {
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
    assert body["result"]["summary"] == "A chart with blue bars."
    assert client.post("/v1/analyze/colors", json={"source": str(source)}).status_code == 200
    assert client.post("/v1/analyze/document", json={"source": str(source)}).status_code == 200
    assert client.post("/v1/analyze/layout", json={"source": str(source)}).status_code == 200
    assert (
        client.post("/v1/analyze/video", json={"source": str(source)}).json()["status"]
        == "completed"
    )


_UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def _normalize(obj: Any, key: str = "") -> Any:
    if key in ("timing_ms", "inference_ms", "total_ms"):
        return "<TIMING>"
    if isinstance(obj, dict):
        return {k: _normalize(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize(v) for v in obj]
    if isinstance(obj, str):
        return _UUID_RE.sub("<UUID>", obj)
    return obj


def test_rest_perceive_parity_with_mcp_uvie_perceive(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    image_service = _FakeImageService()
    document_service = _FakeDocumentService()
    orchestrator = _real_orchestrator(image_service, document_service)
    client, app = _client(tmp_path, orchestrator=orchestrator)
    mcp_registry: ToolRegistry = app.state.tool_registry

    rest_result = client.post("/v1/perceive", json={"source": str(source)}).json()["result"]
    mcp_result = mcp_registry.call_tool("uvie_perceive", {"source": str(source)})["result"]

    assert _normalize(rest_result) == _normalize(mcp_result)


# ---- E. Security and error mapping ------------------------------------------


def test_invalid_and_traversal_paths_rejected(tmp_path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    source = _image(allowed / "img.png")
    outside = _image(tmp_path / "outside.png")
    orch = _FakeOrchestrator()
    client, _ = _client(allowed, orchestrator=orch)

    for path in (str(outside), str(allowed / ".." / "outside.png"), "", r"\\.\C:\secret.png"):
        response = client.post("/v1/perceive", json={"source": path})
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "PATH_NOT_ALLOWED"
        assert "C:\\" not in json.dumps(response.json())
    assert orch.perception_calls == []
    assert source.exists()


@pytest.mark.parametrize(
    "exc,expected_status,expected_code",
    [
        (FileNotFoundError("C:/secret/private.png"), 404, "FILE_NOT_FOUND"),
        (ValueError("bad argument C:/private"), 400, "INVALID_ARGUMENT"),
        (ModelNotConfiguredError("visual_question"), 400, "MODEL_NOT_CONFIGURED"),
        (AdapterUnavailableError("ollama", "C:/private refused"), 503, "ADAPTER_UNAVAILABLE"),
        (MediaValidationError("MEDIA_UNSUPPORTED", "bad format"), 415, "MEDIA_UNSUPPORTED"),
        (MediaValidationError("MEDIA_INVALID", "corrupt"), 422, "MEDIA_INVALID"),
        (RuntimeError("internal trace C:/private"), 500, "INTERNAL_ERROR"),
        (
            type(
                "UnknownCodeError",
                (RuntimeError,),
                {"code": "CUSTOM_PATH_C:/private", "message": "C:/private"},
            )(),
            500,
            "INTERNAL_ERROR",
        ),
        (PathSecurityError("PATH_NOT_ALLOWED", "Path is /secret/private"), 403, "PATH_NOT_ALLOWED"),
    ],
)
def test_error_mapping_and_response_sanitization(
    tmp_path, exc: Exception, expected_status: int, expected_code: str
) -> None:
    source = _image(tmp_path / "img.png")
    orch = _FakeOrchestrator(error=exc)
    client, _ = _client(tmp_path, orchestrator=orch)

    response = client.post(
        "/v1/analyze/visual_question", json={"source": str(source), "question": "Q"}
    )
    assert response.status_code == expected_status
    detail = response.json()["detail"]
    assert set(detail) == {"code", "message", "retryable"}
    assert detail["code"] == expected_code
    assert "C:/private" not in json.dumps(detail)
    assert "/secret/private" not in json.dumps(detail)
    assert "Traceback" not in json.dumps(detail)


def test_output_schema_invalid_maps_to_422(tmp_path) -> None:
    with pytest.raises(Exception) as exc_info:
        _NestedPydantic.model_validate({"tag": 42})
    source = _image(tmp_path / "img.png")
    client, _ = _client(tmp_path, orchestrator=_FakeOrchestrator(error=exc_info.value))
    response = client.post(
        "/v1/analyze/visual_question", json={"source": str(source), "question": "Q"}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == {
        "code": "OUTPUT_SCHEMA_INVALID",
        "message": "The adapter output does not conform to the schema.",
        "retryable": False,
    }


def test_model_timeout_maps_to_504(tmp_path) -> None:
    timeout = type(
        "ModelTimeoutError",
        (RuntimeError,),
        {"code": MODEL_TIMEOUT.code, "message": MODEL_TIMEOUT.message, "retryable": True},
    )()
    source = _image(tmp_path / "img.png")
    client, _ = _client(tmp_path, orchestrator=_FakeOrchestrator(error=timeout))
    response = client.post("/v1/perceive", json={"source": str(source)})
    assert response.status_code == 504
    assert response.json()["detail"]["code"] == "MODEL_TIMEOUT"


# ---- F. Serialization -------------------------------------------------------


class _Colour(StrEnum):
    BLUE = "blue"


@dataclass(frozen=True)
class _NestedDomain:
    identifier: UUID
    observed_at: datetime
    colour: _Colour
    score: float | None = None


class _NestedPydantic(BaseModel):
    tag: str
    nested: _NestedDomain


def test_serialization_handles_domain_objects_and_nested_models(tmp_path) -> None:
    source = _image(tmp_path / "img.png")
    payload = {
        "status": "completed",
        "evidence": [
            _NestedDomain(
                identifier=uuid4(),
                observed_at=datetime(2026, 12, 24, tzinfo=UTC),
                colour=_Colour.BLUE,
            )
        ],
        "wrapper": _NestedPydantic(
            tag="ok",
            nested=_NestedDomain(uuid4(), datetime(2026, 12, 24, tzinfo=UTC), _Colour.BLUE, 0.5),
        ),
        "optional": None,
        "empty": [],
    }
    client, _ = _client(tmp_path, orchestrator=_FakeOrchestrator(reason_payload=payload))

    response = client.post(
        "/v1/analyze/visual_question", json={"source": str(source), "question": "Q"}
    )
    assert response.status_code == 200
    body = response.json()["result"]
    assert body["evidence"][0]["colour"] == "blue"
    assert body["evidence"][0]["score"] is None
    assert body["wrapper"]["nested"]["score"] == 0.5
    assert body["optional"] is None
    assert UUID(body["evidence"][0]["identifier"])
    assert "2026-12-24" in body["evidence"][0]["observed_at"]
