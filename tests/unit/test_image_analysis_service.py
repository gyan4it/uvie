"""Unit tests for the image analysis service."""

from typing import Any
from uuid import uuid4

import pytest

from uvie.application.image_analysis_service import (
    AdapterUnavailableError,
    ImageAnalysisService,
    ModelNotConfiguredError,
)
from uvie.domain.models import AnalysisRequest, MediaAsset, ModelObservation, Task
from uvie.domain.ports import ResultNormalizer, TaskRouter, VisionModelAdapter


class _FakeRouter(TaskRouter):
    def __init__(self, adapter_name: str, supported: bool = True) -> None:
        self._adapter_name = adapter_name
        self._supported = supported
        self.routed_task: str | None = None

    def route(self, request: AnalysisRequest) -> str:
        self.routed_task = str(request.task)
        return self._adapter_name

    def supports(self, task: str) -> bool:
        return self._supported

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def analyze_image(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def analyze_video(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


class _FakeNormalizer(ResultNormalizer):
    def __init__(self, result: Any) -> None:
        self._result = result
        self.normalized_request: Any = None
        self.normalized_observation: Any = None

    def normalize(self, request: AnalysisRequest, observation: ModelObservation) -> Any:
        self.normalized_request = request
        self.normalized_observation = observation
        return self._result


class _FakeAdapter(VisionModelAdapter):
    def __init__(self, observation: ModelObservation) -> None:
        self._observation = observation
        self.called = False

    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake:1", "tasks": ["image.analyze"]}

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy"}

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        self.called = True
        self.last_asset = asset
        self.last_question = question
        return self._observation

    def analyze_video(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


def test_analyze_routes_and_normalizes() -> None:
    observation = ModelObservation(summary="summary", model_id="m:1", runtime="fake")
    result_obj = object()
    router = _FakeRouter("fake")
    normalizer = _FakeNormalizer(result_obj)
    adapter = _FakeAdapter(observation)
    service = ImageAnalysisService(router, normalizer, {"fake": adapter})

    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q", asset_ref=uuid4())
    asset = MediaAsset(source_name="img.png", mime_type="image/png")

    result = service.analyze(request, asset)

    assert result is result_obj
    assert router.routed_task == "image.analyze"
    assert normalizer.normalized_request is request
    assert normalizer.normalized_observation is observation
    assert adapter.called is True
    assert adapter.last_asset is asset
    assert adapter.last_question == "Q"


def test_analyze_unsupported_task_raises() -> None:
    router = _FakeRouter("fake", supported=False)
    normalizer = _FakeNormalizer(object())
    service = ImageAnalysisService(router, normalizer, {})

    request = AnalysisRequest(task=Task.VIDEO_ANALYZE, asset_ref=uuid4())
    asset = MediaAsset(source_name="img.png", mime_type="image/png")

    with pytest.raises(ModelNotConfiguredError) as exc_info:
        service.analyze(request, asset)
    assert exc_info.value.code == "MODEL_NOT_CONFIGURED"


def test_analyze_missing_adapter_raises() -> None:
    router = _FakeRouter("missing")
    normalizer = _FakeNormalizer(object())
    service = ImageAnalysisService(router, normalizer, {})

    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, asset_ref=uuid4())
    asset = MediaAsset(source_name="img.png", mime_type="image/png")

    with pytest.raises(AdapterUnavailableError) as exc_info:
        service.analyze(request, asset)
    assert exc_info.value.code == "ADAPTER_UNAVAILABLE"
