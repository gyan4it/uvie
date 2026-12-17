"""Image analysis application service.

Orchestrates secure media input, task routing, VLM inference and result
normalisation. Business logic lives here; vendor SDKs stay in adapters.
"""

from __future__ import annotations

from uvie.domain.errors import ADAPTER_UNAVAILABLE, MODEL_NOT_CONFIGURED, lookup_error
from uvie.domain.models import AnalysisRequest, AnalysisResult, MediaAsset
from uvie.domain.ports import (
    ResultNormalizer,
    TaskRouter,
    VisionModelAdapter,
)


class AdapterUnavailableError(RuntimeError):
    """Raised when the routed adapter cannot be reached."""

    def __init__(self, adapter: str, reason: str) -> None:
        self.code = lookup_error(ADAPTER_UNAVAILABLE.code).code
        self.message = f"Adapter '{adapter}' is unavailable: {reason}"
        super().__init__(self.message)


class ModelNotConfiguredError(RuntimeError):
    """Raised when no model is configured for the requested task."""

    def __init__(self, task: str) -> None:
        self.code = lookup_error(MODEL_NOT_CONFIGURED.code).code
        self.message = f"No model configured for task '{task}'."
        super().__init__(self.message)


class ImageAnalysisService:
    """Run semantic image analysis through a configured VLM adapter."""

    def __init__(
        self,
        task_router: TaskRouter,
        result_normalizer: ResultNormalizer,
        adapters: dict[str, VisionModelAdapter],
    ) -> None:
        self._task_router = task_router
        self._result_normalizer = result_normalizer
        self._adapters = adapters

    def analyze(self, request: AnalysisRequest, asset: MediaAsset) -> AnalysisResult:
        if not self._task_router.supports(str(request.task)):
            raise ModelNotConfiguredError(str(request.task))

        if str(request.task) == "image.layout":
            try:
                from uvie.application.layout_analysis_service import LayoutAnalysisService
                from uvie.domain.enums import SourceType
                from uvie.domain.models import Finding, ModelObservation
                from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

                analyzer = OpenCVLayoutAnalyzer()
                service = LayoutAnalysisService(analyzer)
                layout_result = service.analyze_layout(asset)
                findings = [
                    Finding(
                        category="layout",
                        label="layout_analysis",
                        description="Deterministic layout analysis",
                        source_type=SourceType.CV,
                        confidence=1.0,
                    )
                ]
                observation = ModelObservation(
                    summary=f"Layout analysis: {layout_result.get('region_count', 0)} regions",
                    findings=findings,
                    measurements=layout_result,
                    limitations=[],
                    model_id="opencv",
                    runtime="local",
                )
                return self._result_normalizer.normalize(request, observation)
            except Exception:  # noqa: S110 - optional layout path; fall through to adapter
                pass

        adapter_name = self._task_router.route(request)
        adapter = self._adapters.get(adapter_name)
        if adapter is None:
            raise AdapterUnavailableError(adapter_name, "not registered")

        observation = adapter.analyze_image(asset, request.question or "", request.options or {})
        return self._result_normalizer.normalize(request, observation)
