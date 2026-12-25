"""Shared default application dependency construction for UVIE transports.

Both MCP (``build_default_server``) and REST (``create_default_app``) build the
same application service graph and one canonical
:class:`DefaultVisualReasoningOrchestrator` from it. Keeping construction in one
place prevents duplicate orchestration engines or divergent service configuration
between transports.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from uvie.application.cache import CacheManager
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.inference_reliability import (
    ReliabilityPolicy,
    ReliableVisionAdapter,
)
from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.application.ollama_model_service import OllamaModelService
from uvie.application.pdf_analysis_service import PDFAnalysisService
from uvie.application.provenance_capture import diagnostics_callback
from uvie.application.result_normalizer import DefaultResultNormalizer
from uvie.application.routing import PolicyTaskRouter, RoutingPolicy
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.virl import VisionInferenceReliabilityLayer
from uvie.application.visual_reasoning_service import DefaultVisualReasoningOrchestrator
from uvie.domain.config import UvieConfig
from uvie.domain.ports import VisionModelAdapter
from uvie.intelligence.cv import OpenCVLayoutAnalyzer, PillowColorAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
from uvie.intelligence.video import OpenCVVideoProcessor


@dataclass(frozen=True)
class DefaultDependencies:
    """One shared application service graph and canonical orchestrator."""

    adapter: VisionModelAdapter
    underlying_adapter: VisionModelAdapter
    virl: VisionInferenceReliabilityLayer
    reliability_policy: ReliabilityPolicy
    task_router: PolicyTaskRouter
    result_normalizer: DefaultResultNormalizer
    adapters: dict[str, VisionModelAdapter]
    image_service: ImageAnalysisService
    color_service: ColorAnalysisService
    document_service: DocumentAnalysisService
    layout_service: LayoutAnalysisService
    video_service: VideoAnalysisService
    orchestrator: DefaultVisualReasoningOrchestrator
    pdf_service: PDFAnalysisService
    ollama_service: OllamaModelService

    def close(self) -> None:
        """Release shared resources owned by this dependency graph."""
        self.ollama_service.close()


def build_default_dependencies(config: UvieConfig) -> DefaultDependencies:
    """Build the default services and one shared orchestrator from ``config``."""
    from uvie.adapters.models.ollama_adapter import OllamaAdapter

    ollama_service = OllamaModelService(
        base_url=str(config.models.ollama.base_url),
        vision_model_id=str(config.models.ollama.model_id),
        text_model_id=str(config.models.ollama.text_model_id),
        timeout_seconds=int(config.models.ollama.timeout_seconds),
        connection_timeout_seconds=int(config.models.ollama.connection_timeout_seconds),
        vision_capability=str(config.models.ollama.vision_capability),
    )
    underlying_adapter = OllamaAdapter(
        base_url=str(config.models.ollama.base_url),
        model_id=str(config.models.ollama.model_id),
        timeout_seconds=int(config.models.ollama.timeout_seconds),
        max_input_dimension=int(config.vision.default_max_dimension),
        connection_timeout_seconds=int(config.models.ollama.connection_timeout_seconds),
        client=ollama_service.client,
        request_options=dict(config.models.ollama.request_options),
    )
    timeout_seconds = float(config.models.ollama.timeout_seconds)
    virl = VisionInferenceReliabilityLayer(
        model_id=str(config.models.ollama.model_id),
        timeout_seconds=timeout_seconds,
    )
    reliability_policy = ReliabilityPolicy(
        max_retries=int(config.models.ollama.retries),
        inference_timeout_seconds=timeout_seconds,
        overall_deadline_seconds=timeout_seconds,
    )
    # One VIRL-backed wrapper around the single existing OllamaAdapter. MCP and
    # REST share this exact graph via build_default_dependencies().
    adapter = ReliableVisionAdapter(
        underlying_adapter,
        virl=virl,
        policy=reliability_policy,
        # C1.4: the same diagnostics emitted for reliability observability feed
        # domain provenance (model id + measured duration only). No second
        # inference call is made for provenance capture.
        on_diagnostics=diagnostics_callback(),
    )
    adapters: dict[str, Any] = {"ollama": adapter}
    task_router = PolicyTaskRouter(
        adapters,
        RoutingPolicy(
            task_to_adapter={
                "image.analyze": "ollama",
                "visual_question": "ollama",
                "image.layout": "ollama",
            }
        ),
    )
    normalizer = DefaultResultNormalizer()
    cache: CacheManager | None = None
    if config.processing.cache_enabled:
        cache_root = (
            Path(config.processing.cache_dir).expanduser()
            if config.processing.cache_dir
            else Path.home() / ".uvie" / "vlm_cache"
        )
        cache = CacheManager(cache_root)
    image_service = ImageAnalysisService(task_router, normalizer, adapters, cache=cache)

    color_service = ColorAnalysisService(PillowColorAnalyzer())
    # Quality-gated preprocessing is a no-op on readable images and falls back
    # to the untouched source on failure, preserving the OCR contract.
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
    # C1.5: one PDF service bound to the same canonical per-page orchestrator.
    # PDF resource limits reuse existing security configuration; no new model,
    # worker, persistence layer or REST route is introduced.
    pdf_service = PDFAnalysisService(
        perceive_page=orchestrator.reason_perception,
        max_file_bytes=int(config.security.max_file_size_mb) * 1024 * 1024,
        max_raster_pixels=int(config.security.max_pixels),
    )
    return DefaultDependencies(
        adapter=adapter,
        underlying_adapter=underlying_adapter,
        virl=virl,
        reliability_policy=reliability_policy,
        task_router=task_router,
        result_normalizer=normalizer,
        adapters=adapters,
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        orchestrator=orchestrator,
        pdf_service=pdf_service,
        ollama_service=ollama_service,
    )
