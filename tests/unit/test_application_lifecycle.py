"""Unit tests for D4 application lifecycle management."""

from __future__ import annotations

from uvie.api.app import create_app
from uvie.application.default_dependencies import build_default_dependencies
from uvie.application.ollama_model_service import OllamaModelService
from uvie.domain.config import UvieConfig


def test_default_dependencies_close_is_idempotent() -> None:
    deps = build_default_dependencies(UvieConfig())
    deps.close()
    deps.close()  # must not raise
    with __import__("pytest").raises(RuntimeError):
        deps.ollama_service.list_models()


def test_create_app_stores_and_closes_ollama_service() -> None:
    from fastapi.testclient import TestClient

    deps = build_default_dependencies(UvieConfig())
    app = create_app(
        config=UvieConfig(),
        image_service=deps.image_service,
        color_service=deps.color_service,
        document_service=deps.document_service,
        layout_service=deps.layout_service,
        video_service=deps.video_service,
        task_router=deps.task_router,
        result_normalizer=deps.result_normalizer,
        adapters=deps.adapters,
        ollama_service=deps.ollama_service,
    )
    assert app.state.ollama_service is deps.ollama_service
    with TestClient(app):
        pass
    # Lifespan shutdown closes the shared client.
    with __import__("pytest").raises(RuntimeError):
        deps.ollama_service.list_models()


def test_ollama_service_close_is_idempotent() -> None:
    service = OllamaModelService(
        base_url="http://127.0.0.1:11434",
        vision_model_id="CONFIGURE_AFTER_BENCHMARK",
        executable_lookup=lambda: None,
    )
    service.close()
    service.close()
