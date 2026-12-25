"""FastAPI application factory for UVIE.

Builds a FastAPI app with all UVIE REST routes wired to the application
services. Services are injected so the same app can run with real adapters
or with fakes for testing / offline use.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.api.routes import create_router
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.ollama_model_service import OllamaModelService
from uvie.application.pdf_analysis_service import PDFAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.visual_reasoning_service import VisualReasoningOrchestrator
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
    orchestrator: VisualReasoningOrchestrator | None = None,
    pdf_service: PDFAnalysisService | None = None,
    ollama_service: OllamaModelService | None = None,
) -> FastAPI:
    """Create the UVIE FastAPI application with all routes registered."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        yield
        service = getattr(application.state, "ollama_service", None)
        if service is not None:
            try:
                service.close()
            except Exception:  # noqa: BLE001, S110
                pass

    app = FastAPI(
        title="UVIE",
        description="Universal Vision Intelligence Engine - local-first visual-intelligence service.",
        version="2.2.1",
        lifespan=lifespan,
    )

    roots = list(allowed_roots or config.security.allowed_input_roots)

    router = create_router(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        allowed_roots=roots,
        orchestrator=orchestrator,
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
    # Phase C1.2: one canonical orchestrator shared by REST routes and the
    # in-process ToolRegistry exposed on app.state (MCP-compatible surface).
    app.state.orchestrator = orchestrator
    # C1.5: optional shared PDF service; no REST PDF route is added.
    app.state.pdf_service = pdf_service
    app.state.ollama_service = ollama_service
    app.state.tool_registry = ToolRegistry(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=roots,
        video_service=video_service,
        orchestrator=orchestrator,
        pdf_service=pdf_service,
    )

    return app


def create_default_app(config: UvieConfig | None = None) -> FastAPI:
    """Build an app wired with the configured local adapters and orchestrator.

    Uses the same shared dependency construction as the MCP server so both
    transports run through one canonical ``VisualReasoningOrchestrator`` and one
    ``PolicyTaskRouter``. Configuration selects the local Ollama model; no
    model is downloaded here.
    """
    from uvie.application.default_dependencies import build_default_dependencies

    config = config or UvieConfig()
    deps = build_default_dependencies(config)

    return create_app(
        config=config,
        image_service=deps.image_service,
        color_service=deps.color_service,
        document_service=deps.document_service,
        layout_service=deps.layout_service,
        video_service=deps.video_service,
        task_router=deps.task_router,
        result_normalizer=deps.result_normalizer,
        adapters=deps.adapters,
        allowed_roots=config.security.allowed_input_roots,
        orchestrator=deps.orchestrator,
        pdf_service=deps.pdf_service,
        ollama_service=deps.ollama_service,
    )
