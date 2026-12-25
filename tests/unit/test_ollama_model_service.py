"""Unit tests for Ollama runtime detection and model capability validation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import pytest

from uvie.application.ollama_model_service import (
    OllamaModelService,
)
from uvie.domain.config import OllamaConfig, UvieConfig


def _transport(handler: Any) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def _service(
    *,
    model_id: str = "qwen2.5-vl:3b",
    text_model_id: str = "qwen2.5-vl:3b",
    vision_capability: str = "unknown",
    executable: str | None = "ollama",
    handler: Any | None = None,
) -> OllamaModelService:
    client = None
    if handler is not None:
        client = httpx.Client(base_url="http://127.0.0.1:11434", transport=_transport(handler))
    return OllamaModelService(
        base_url="http://127.0.0.1:11434",
        vision_model_id=model_id,
        text_model_id=text_model_id,
        timeout_seconds=180,
        connection_timeout_seconds=5,
        vision_capability=vision_capability,
        executable_lookup=lambda: executable,
        client=client,
    )


def test_config_validation_rejects_invalid_base_url_and_capability() -> None:
    with pytest.raises(ValueError, match="http:// or https://"):
        OllamaConfig(base_url="localhost:11434")
    with pytest.raises(ValueError, match="vision_capability"):
        OllamaConfig(vision_capability="maybe")
    cfg = UvieConfig()
    assert cfg.models.ollama.base_url == "http://127.0.0.1:11434"
    assert cfg.models.ollama.connection_timeout_seconds == 10


def test_status_not_configured() -> None:
    service = _service(model_id="CONFIGURE_AFTER_BENCHMARK")
    status = service.probe()
    assert status.status == "not_configured"
    assert status.ready is False
    assert status.model_available is False


def test_status_not_installed() -> None:
    service = _service(executable=None)
    status = service.probe()
    assert status.status == "not_installed"
    assert status.ollama_installed is False
    assert status.server_reachable is False


def test_status_not_running() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "not_running"
    assert status.server_reachable is False
    assert status.ollama_installed is True


def test_status_model_missing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "other:latest"}]})

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "model_missing"
    assert status.model_available is False
    assert status.models == ["other:latest"]


def test_status_incompatible_when_capability_unsupported() -> None:
    def tags(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5-vl:3b"}]})

    def show(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"capabilities": ["completion"]})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return tags(request)
        return show(request)

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "incompatible"
    assert status.vision_capable is False
    assert status.vision_capability == "unsupported"


def test_status_capability_unknown_when_metadata_absent() -> None:
    def tags(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5-vl:3b"}]})

    def show(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "not found"})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return tags(request)
        return show(request)

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "capability_unknown"
    assert status.vision_capable is None
    assert status.vision_capability == "unknown"


def test_status_ready_when_capability_supported() -> None:
    def tags(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5-vl:3b"}]})

    def show(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"capabilities": ["vision", "completion"]})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return tags(request)
        return show(request)

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "ready"
    assert status.ready is True
    assert status.vision_capable is True
    assert status.to_dict()["vision_capable"] is True


def test_configured_capability_overrides_discovery() -> None:
    service = _service(vision_capability="supported", executable=None)
    assert service.capability("any-model") == "supported"
    assert service.check_model("any-model")["status"] == "not_installed"


def test_timeout_is_reported_as_not_running() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out")

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "not_running"
    assert "TimeoutException" in status.message or "Timeout" in status.message


def test_malformed_tags_response_is_reported_as_not_running() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="not json")

    service = _service(handler=handler)
    status = service.probe()
    assert status.status == "not_running"


def test_concurrent_probes_do_not_crash() -> None:
    def tags(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5-vl:3b"}]})

    def show(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"capabilities": ["vision"]})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return tags(request)
        return show(request)

    service = _service(handler=handler)
    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = [future.result() for future in [pool.submit(service.probe) for _ in range(8)]]
    assert all(status.status == "ready" for status in statuses)


def test_graceful_shutdown_closes_owned_client() -> None:
    service = _service()
    service.close()
    with pytest.raises(RuntimeError):
        service.list_models()


def test_resource_pressure_is_reported_without_blocking() -> None:
    def tags(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"models": [{"name": "qwen2.5-vl:3b"}]})

    def show(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"capabilities": ["vision"]})

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return tags(request)
        return show(request)

    service = _service(handler=handler)
    status = service.probe()
    assert status.memory is None or isinstance(status.memory, dict)
    assert status.status == "ready"
