"""Phase C1.3 integration: one VIRL boundary shared by REST and MCP.

Uses the real :class:`OllamaAdapter` with an ``httpx.MockTransport`` so no
network, model download or second inference engine is involved. Both transports
run through the same injected adapter instance and reliability policy.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from uvie.adapters.mcp.server import UvieMCPServer, build_default_server
from uvie.adapters.mcp.tools import _map_exception
from uvie.adapters.models.ollama_adapter import OllamaAdapter
from uvie.api.app import create_app, create_default_app
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.default_dependencies import build_default_dependencies
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.inference_reliability import (
    InferenceDiagnostics,
    ReliabilityPolicy,
    ReliableVisionAdapter,
    VIRLInferenceError,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.result_normalizer import DefaultResultNormalizer
from uvie.application.routing import PolicyTaskRouter, RoutingPolicy
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.virl import InferenceOutcome, VisionInferenceReliabilityLayer
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.config import UvieConfig
from uvie.domain.enums import Task
from uvie.domain.errors import lookup_error
from uvie.domain.models import AnalysisRequest, MediaAsset, ModelObservation
from uvie.intelligence.cv import OpenCVLayoutAnalyzer, PillowColorAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
from uvie.intelligence.video import OpenCVVideoProcessor

VALID_RESPONSE = '{"summary": "A blue chart", "claims": [{"statement": "A blue chart is visible"}]}'


def _image(tmp_path: Path) -> Path:
    path = tmp_path / "chart.png"
    Image.new("RGB", (32, 32), "blue").save(path)
    return path


class _HttpSequence:
    """Mock HTTP handler returning a scripted sequence of /api/generate replies."""

    def __init__(self, responses: list[tuple[int, Any]]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        status, body = self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]
        return httpx.Response(status, json=body)


def _shared_stack(
    tmp_path: Path,
    responses: list[tuple[int, Any]],
    diagnostics: list[InferenceDiagnostics],
) -> tuple[TestClient, UvieMCPServer, _HttpSequence, ReliableVisionAdapter]:
    config = UvieConfig(
        processing={"cache_enabled": False},
        models={"ollama": {"model_id": "fake-vlm:1", "retries": 1}},
    )
    underlying = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="fake-vlm:1")
    handler = _HttpSequence(responses)
    underlying._client = httpx.Client(
        base_url="http://127.0.0.1:11434",
        transport=httpx.MockTransport(handler),
        timeout=httpx.Timeout(10.0),
    )
    policy = ReliabilityPolicy(max_retries=1, backoff_base_seconds=0.0)
    reliable = ReliableVisionAdapter(
        underlying,
        virl=VisionInferenceReliabilityLayer(model_id="fake-vlm:1", timeout_seconds=10.0),
        policy=policy,
        on_diagnostics=diagnostics.append,
    )
    adapters = {"ollama": reliable}
    router = PolicyTaskRouter(
        adapters,
        RoutingPolicy(task_to_adapter={"image.analyze": "ollama", "visual_question": "ollama"}),
    )
    normalizer = DefaultResultNormalizer()
    image_service = ImageAnalysisService(router, normalizer, adapters, cache=None)
    color_service = ColorAnalysisService(PillowColorAnalyzer())
    document_service = DocumentAnalysisService(TesseractOCRAdapter(preprocess="adaptive"))
    layout_service = LayoutAnalysisService(OpenCVLayoutAnalyzer())
    video_service = VideoAnalysisService(OpenCVVideoProcessor())
    orchestrator = DefaultVisualReasoningOrchestrator(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
    )
    roots = [str(tmp_path)]
    app = create_app(
        config=config,
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        task_router=router,
        result_normalizer=normalizer,
        adapters=adapters,
        allowed_roots=roots,
        orchestrator=orchestrator,
    )
    server = UvieMCPServer(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=roots,
        video_service=video_service,
        orchestrator=orchestrator,
    )
    return TestClient(app), server, handler, reliable


# ---- A. Shared default construction -----------------------------------------


def test_default_dependencies_wrap_one_ollama_adapter_with_shared_policy() -> None:
    config = UvieConfig()
    deps = build_default_dependencies(config)
    assert isinstance(deps.underlying_adapter, OllamaAdapter)
    assert isinstance(deps.adapter, ReliableVisionAdapter)
    assert deps.adapter.adapter is deps.underlying_adapter
    assert deps.adapter.virl is deps.virl
    assert deps.adapters["ollama"] is deps.adapter
    assert deps.reliability_policy.max_retries == config.models.ollama.retries
    assert deps.task_router.route(AnalysisRequest(task=Task.IMAGE_ANALYZE)) == "ollama"


def test_default_rest_and_mcp_constructors_use_same_reliability_implementation() -> None:
    app = create_default_app(UvieConfig())
    server = build_default_server()
    for adapter in (
        app.state.adapters["ollama"],
        server._registry._image_service._adapters["ollama"],
    ):
        assert isinstance(adapter, ReliableVisionAdapter)
        assert isinstance(adapter.adapter, OllamaAdapter)
        assert adapter.policy.max_retries == UvieConfig().models.ollama.retries
    assert app.state.orchestrator._image_service is app.state.image_service
    assert server._registry._orchestrator._image_service is server._registry._image_service


# ---- B. One shared boundary across REST and MCP -----------------------------


def test_rest_and_mcp_share_exact_adapter_instance_and_recover_from_transient_failure(
    tmp_path: Path,
) -> None:
    diagnostics: list[InferenceDiagnostics] = []
    responses = [(503, {"error": "temporarily unavailable"}), (200, {"response": VALID_RESPONSE})]
    client, server, handler, reliable = _shared_stack(tmp_path, responses, diagnostics)
    source = _image(tmp_path)

    rest = client.post("/v1/analyze/image", json={"source": str(source)})
    assert rest.status_code == 200
    assert rest.json()["status"] == "completed"

    mcp = server._registry.call_tool("uvie_analyze_image", {"source": str(source)})
    assert mcp["status"] == "completed"

    # Both requests used the same wrapped adapter and the same policy: REST
    # recovered from the initial 503 on its second attempt; MCP then succeeded
    # on its first attempt against the mocked provider.
    assert handler.calls == 3
    assert server._registry._image_service._adapters["ollama"] is reliable
    assert len(diagnostics) == 3
    assert diagnostics[0].recovery_outcome == "retry_scheduled"
    assert diagnostics[0].failure_category == "MODEL_UNAVAILABLE"
    assert diagnostics[1].retry_count == 1
    assert diagnostics[1].attempts == 2
    assert diagnostics[1].recovery_outcome == "recovered_after_retry"
    assert diagnostics[1].failure_category == "NONE"
    assert diagnostics[2].retry_count == 0
    assert diagnostics[2].attempts == 1
    assert diagnostics[2].recovery_outcome == "first_attempt_success"


@pytest.mark.parametrize("body", ["", '{"claims": [{"statement": ""}]}', "{not json}"])
def test_invalid_model_output_rejected_by_both_transports(tmp_path: Path, body: str) -> None:
    diagnostics: list[InferenceDiagnostics] = []
    client, server, handler, _ = _shared_stack(tmp_path, [(200, {"response": body})], diagnostics)
    source = _image(tmp_path)

    rest = client.post("/v1/analyze/image", json={"source": str(source)})
    assert rest.status_code == 422
    assert rest.json()["detail"]["code"] == "OUTPUT_SCHEMA_INVALID"

    # Direct VLM question path propagates the curated error over MCP.
    mcp_question = server._registry.call_tool(
        "uvie_visual_question", {"source": str(source), "question": "Describe"}
    )
    assert mcp_question["status"] == "error"
    assert mcp_question["error"]["code"] == "OUTPUT_SCHEMA_INVALID"

    # Unified perception keeps deterministic measurements but promotes no
    # invalid model output into claims/findings.
    mcp_perception = server._registry.call_tool("uvie_analyze_image", {"source": str(source)})
    assert mcp_perception["status"] == "completed"
    assert mcp_perception["result"]["perception"]["claims"] == []
    assert mcp_perception["result"]["perception"]["vlm"]["used"] is False

    # Empty responses get one bounded retry; malformed structured responses
    # fail permanently on the first attempt.
    expected_calls = 6 if body == "" else 3
    assert handler.calls == expected_calls
    assert len(diagnostics) == expected_calls
    assert all(d.schema_valid is False for d in diagnostics)
    assert all(d.claim_count == 0 for d in diagnostics)


def test_virl_error_maps_to_curated_rest_and_mcp_errors() -> None:
    diagnostics = InferenceDiagnostics(
        model_id="fake-vlm:1",
        outcome="FAILED_TRANSPORT",
        duration_ms=1.0,
        timeout_occurred=False,
        retry_count=1,
        attempts=2,
        failure_category="ADAPTER_UNAVAILABLE",
        recovery_outcome="exhausted_retries",
        deadline_exceeded=False,
    )
    error = VIRLInferenceError(
        "ADAPTER_UNAVAILABLE",
        InferenceOutcome.FAILED_TRANSPORT,
        diagnostics,
    )
    assert error.message == lookup_error("ADAPTER_UNAVAILABLE").message
    assert error.retryable is True
    mapped = _map_exception(error)
    assert mapped == {
        "status": "error",
        "error": {
            "code": "ADAPTER_UNAVAILABLE",
            "message": lookup_error("ADAPTER_UNAVAILABLE").message,
            "retryable": True,
        },
    }


class _PlainAdapter:
    """Unwrapped adapter proving existing DI contracts still work."""

    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "plain", "model_id": "plain:1", "tasks": ["image.analyze"]}

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        return ModelObservation(summary="plain observation", model_id="plain:1")


def test_existing_dependency_injection_still_works_without_virl_wrapper(tmp_path: Path) -> None:
    """Direct service construction with a plain adapter remains valid."""
    adapters = {"plain": _PlainAdapter()}
    service = ImageAnalysisService(PolicyTaskRouter(adapters), DefaultResultNormalizer(), adapters)
    asset = MediaAsset(source_name="x.png", storage_ref=str(_image(tmp_path)))
    result = service.analyze(AnalysisRequest(question="q"), asset)
    assert result.status.value == "completed"
    assert result.summary == "plain observation"
