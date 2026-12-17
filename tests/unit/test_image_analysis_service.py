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
    def __init__(
        self,
        observation: ModelObservation,
        capabilities: dict[str, Any] | None = None,
    ) -> None:
        self._observation = observation
        self._capabilities = capabilities or {
            "adapter": "fake",
            "model_id": "fake:1",
            "tasks": ["image.analyze"],
        }
        self.called = False
        self.calls = 0

    def capabilities(self) -> dict[str, Any]:
        return dict(self._capabilities)

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy"}

    def analyze_image(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        self.called = True
        self.calls += 1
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


# --------------------------------------------------------------------------
# Scoped VLM cache (G-02: CacheManager for VLM observations only)
# --------------------------------------------------------------------------


def _cached_setup(
    tmp_path: Any,
    observation: ModelObservation | None = None,
    capabilities: dict[str, Any] | None = None,
) -> tuple[ImageAnalysisService, _FakeAdapter, Any]:
    from uvie.application.cache import CacheManager
    from uvie.application.result_normalizer import DefaultResultNormalizer

    adapter = _FakeAdapter(
        observation or ModelObservation(summary="fresh summary", model_id="fake:1", runtime="fake"),
        capabilities=capabilities,
    )
    cache = CacheManager(tmp_path / "cache")
    service = ImageAnalysisService(
        _FakeRouter("fake"),
        DefaultResultNormalizer(),
        {"fake": adapter},
        cache=cache,
    )
    return service, adapter, cache


def _asset(tmp_path: Any, data: bytes = b"image-bytes-v1", name: str = "img.png") -> MediaAsset:
    path = tmp_path / name
    path.write_bytes(data)
    return MediaAsset(
        source_name=name,
        mime_type="image/png",
        storage_ref=str(path),
        width=10,
        height=10,
    )


def test_vlm_cache_hit_skips_second_adapter_call(tmp_path: Any) -> None:
    service, adapter, _cache = _cached_setup(tmp_path)
    asset = _asset(tmp_path)
    first_request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")
    second_request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")

    first = service.analyze(first_request, asset)
    second = service.analyze(second_request, asset)

    assert adapter.calls == 1
    assert first.summary == second.summary == "fresh summary"
    assert second.model is not None and second.model.model_id == "fake:1"


def test_vlm_cache_key_changes_with_prompt_options_and_input(tmp_path: Any) -> None:
    service, adapter, _cache = _cached_setup(tmp_path)
    asset = _asset(tmp_path)

    service.analyze(AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q1"), asset)
    service.analyze(AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q2"), asset)
    service.analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q2", options={"detail": "high"}),
        asset,
    )
    changed = _asset(tmp_path, data=b"image-bytes-v2")
    service.analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q2", options={"detail": "high"}),
        changed,
    )
    # A different model identity must never reuse another model's cache entry.
    adapter._capabilities["model_id"] = "fake:2"
    service.analyze(
        AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Q2", options={"detail": "high"}),
        changed,
    )

    assert adapter.calls == 5


def test_vlm_cache_corrupt_entry_falls_back_to_adapter(tmp_path: Any) -> None:
    service, adapter, cache = _cached_setup(tmp_path)
    asset = _asset(tmp_path)
    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")

    first = service.analyze(request, asset)
    cache_file = next(cache.cache_dir.glob("*.json"))
    cache_file.write_text('{"unexpected": true}', encoding="utf-8")
    second = service.analyze(request, asset)

    assert adapter.calls == 2
    assert first.summary == second.summary == "fresh summary"


def test_vlm_cache_skips_observations_with_structured_findings(tmp_path: Any) -> None:
    from uvie.domain.models import Finding

    observation = ModelObservation(
        summary="structured",
        findings=[Finding(label="chart", description="A chart is present.")],
        model_id="fake:1",
        runtime="fake",
    )
    service, adapter, _cache = _cached_setup(tmp_path, observation=observation)
    asset = _asset(tmp_path)
    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")

    service.analyze(request, asset)
    service.analyze(request, asset)

    assert adapter.calls == 2


def test_no_cache_configured_keeps_direct_inference(tmp_path: Any) -> None:
    from uvie.application.result_normalizer import DefaultResultNormalizer

    adapter = _FakeAdapter(
        ModelObservation(summary="fresh summary", model_id="fake:1", runtime="fake")
    )
    service = ImageAnalysisService(
        _FakeRouter("fake"), DefaultResultNormalizer(), {"fake": adapter}
    )
    asset = _asset(tmp_path)
    request = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe it.")

    service.analyze(request, asset)
    service.analyze(request, asset)

    assert adapter.calls == 2
