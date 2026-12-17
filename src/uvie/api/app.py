"""FastAPI application factory for UVIE.

Builds a FastAPI app with all UVIE REST routes wired to the application
services. Services are injected so the same app can run with real adapters
or with fakes for testing / offline use.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.api.routes import create_router
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.domain.config import UvieConfig
from uvie.domain.ports import (
    ResultNormalizer,
    TaskRouter,
    VisionModelAdapter,
)


def create_app(
    *,
    config: UvieConfig,
    image_service: ImageAnalysisService,
    color_service: ColorAnalysisService,
    document_service: DocumentAnalysisService,
    layout_service: LayoutAnalysisService,
    video_service: VideoAnalysisService,
    task_router: TaskRouter,
    result_normalizer: ResultNormalizer,
    adapters: dict[str, VisionModelAdapter],
    allowed_roots: list[str] | None = None,
) -> FastAPI:
    """Create the UVIE FastAPI application with all routes registered."""
    app = FastAPI(
        title="UVIE",
        description="Universal Vision Intelligence Engine - local-first visual-intelligence service.",
        version="0.1.0",
    )

    roots = list(allowed_roots or config.security.allowed_input_roots)

    router = create_router(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        allowed_roots=roots,
    )
    app.include_router(router)

    # Expose the tool registry and services on app state for the SDK / MCP.
    app.state.config = config
    app.state.image_service = image_service
    app.state.color_service = color_service
    app.state.document_service = document_service
    app.state.layout_service = layout_service
    app.state.video_service = video_service
    app.state.task_router = task_router
    app.state.result_normalizer = result_normalizer
    app.state.adapters = adapters
    app.state.allowed_roots = roots
    app.state.tool_registry = ToolRegistry(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=roots,
        video_service=video_service,
    )

    return app


def create_default_app(config: UvieConfig | None = None) -> FastAPI:
    """Build an app wired with fake (no-model) adapters.

    The MCP server and REST API are immediately discoverable and callable
    without downloading any model. Real-model adapters require explicit
    benchmark and licence approval; swap them in via configuration before
    enabling real inference.
    """
    from uvie.adapters.models.ollama_adapter import OllamaAdapter
    from uvie.application.image_analysis_service import ImageAnalysisService
    from uvie.application.result_normalizer import DefaultResultNormalizer
    from uvie.domain.ports import TaskRouter

    config = config or UvieConfig()

    class _FakeTaskRouter(TaskRouter):
        def route(self, request: Any) -> str:
            return "ollama"

        def supports(self, task: str) -> bool:
            return task in ("image.analyze", "visual_question")

        def capabilities(self) -> dict[str, Any]:
            return {}

        def health_check(self) -> dict[str, Any]:
            return {"status": "healthy"}

        def analyze_image(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
            raise NotImplementedError

        def analyze_video(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
            raise NotImplementedError

        def close(self) -> None:
            return None

    adapter = OllamaAdapter(
        base_url=config.models.ollama.base_url,
        model_id=config.models.ollama.model_id,
        timeout_seconds=config.models.ollama.timeout_seconds,
    )
    router = _FakeTaskRouter()
    normalizer = DefaultResultNormalizer()
    from pathlib import Path

    from uvie.application.cache import CacheManager

    cache = None
    if config.processing.cache_enabled:
        cache_root = (
            Path(config.processing.cache_dir).expanduser()
            if config.processing.cache_dir
            else Path.home() / ".uvie" / "vlm_cache"
        )
        cache = CacheManager(cache_root)
    image_service = ImageAnalysisService(router, normalizer, {"ollama": adapter}, cache=cache)

    from uvie.intelligence.cv import OpenCVLayoutAnalyzer, PillowColorAnalyzer
    from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
    from uvie.intelligence.video import OpenCVVideoProcessor

    color_service = ColorAnalysisService(PillowColorAnalyzer())
    document_service = DocumentAnalysisService(TesseractOCRAdapter())
    layout_service = LayoutAnalysisService(OpenCVLayoutAnalyzer())
    video_service = VideoAnalysisService(OpenCVVideoProcessor())

    return create_app(
        config=config,
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        task_router=router,
        result_normalizer=normalizer,
        adapters={"ollama": adapter},
        allowed_roots=config.security.allowed_input_roots,
    )
