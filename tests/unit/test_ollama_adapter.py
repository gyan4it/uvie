"""Unit tests for the Ollama adapter using mocked HTTP transport."""

import json
from typing import Any

import httpx
import pytest

from uvie.adapters.models.ollama_adapter import (
    AdapterUnavailableError,
    ModelNotConfiguredError,
    OllamaAdapter,
)
from uvie.domain.models import MediaAsset


def _transport(handler: Any) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def _json_handler(status: int, payload: Any) -> Any:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, json=payload)

    return handler


def test_capabilities_returns_tasks() -> None:
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    caps = adapter.capabilities()
    assert "image.analyze" in caps["tasks"]
    assert "visual_question" in caps["tasks"]
    assert caps["adapter"] == "ollama"
    adapter.close()


def test_health_check_healthy_when_model_available() -> None:
    transport = _transport(_json_handler(200, {"models": [{"name": "qwen2.5-vl:3b:latest"}]}))
    adapter = OllamaAdapter(
        base_url="http://127.0.0.1:11434",
        model_id="qwen2.5-vl:3b",
        timeout_seconds=180,
    )
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=transport)
    health = adapter.health_check()
    assert health["status"] == "healthy"
    assert health["model_available"] is True
    adapter.close()


def test_health_check_degraded_when_model_missing() -> None:
    transport = _transport(_json_handler(200, {"models": [{"name": "other:latest"}]}))
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=transport)
    health = adapter.health_check()
    assert health["status"] == "degraded"
    assert health["model_available"] is False
    adapter.close()


def test_analyze_image_returns_observation(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["model"] == "qwen2.5-vl:3b"
        assert len(body["images"]) == 1
        assert body["stream"] is False
        return httpx.Response(
            200,
            json={"response": "A chart.", "total_duration": 500000000},
        )

    transport = _transport(handler)
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=transport)

    asset = MediaAsset(source_name="img.png", mime_type="image/png", storage_ref=str(img))
    observation = adapter.analyze_image(asset, "Describe it.", {})

    assert observation.summary == "A chart."
    assert observation.model_id == "qwen2.5-vl:3b"
    assert observation.runtime == "ollama"
    assert observation.timing_ms["total"] == 500
    adapter.close()


def test_analyze_image_not_configured_raises(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="CONFIGURE_AFTER_BENCHMARK")
    asset = MediaAsset(source_name="img.png", mime_type="image/png", storage_ref=str(img))
    with pytest.raises(ModelNotConfiguredError) as exc_info:
        adapter.analyze_image(asset, "Q", {})
    assert exc_info.value.code == "MODEL_NOT_CONFIGURED"
    adapter.close()


def test_analyze_image_connection_error_raises(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    transport = _transport(handler)
    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=transport)

    asset = MediaAsset(source_name="img.png", mime_type="image/png", storage_ref=str(img))
    with pytest.raises(AdapterUnavailableError) as exc_info:
        adapter.analyze_image(asset, "Q", {})
    assert exc_info.value.code == "ADAPTER_UNAVAILABLE"
    adapter.close()


def test_cache_identity_includes_model_digest() -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.path)
        return httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5-vl:3b", "digest": "sha256:abc123"}]},
        )

    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=_transport(handler))

    first = adapter.cache_identity()
    second = adapter.cache_identity()

    assert first == {
        "adapter": "ollama",
        "model_id": "qwen2.5-vl:3b",
        "model_digest": "sha256:abc123",
    }
    assert second == first
    # Digest lookup is cached on the adapter (one tags request total).
    assert requests == ["/api/tags"]
    adapter.close()


def test_cache_identity_falls_back_when_ollama_unreachable() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    adapter = OllamaAdapter(base_url="http://127.0.0.1:11434", model_id="qwen2.5-vl:3b")
    adapter._client = httpx.Client(base_url="http://127.0.0.1:11434", transport=_transport(handler))

    assert adapter.cache_identity() == {
        "adapter": "ollama",
        "model_id": "qwen2.5-vl:3b",
        "model_digest": None,
    }
    adapter.close()
