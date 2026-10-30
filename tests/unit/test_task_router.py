"""Unit tests for the task router."""

from typing import Any

import pytest

from uvie.application.task_router import DefaultTaskRouter, UnsupportedTaskError
from uvie.domain.models import AnalysisRequest, MediaAsset
from uvie.domain.ports import VisionModelAdapter


class _FakeAdapter(VisionModelAdapter):
    def __init__(self, tasks: list[str]) -> None:
        self._tasks = tasks

    def capabilities(self) -> dict[str, Any]:
        return {"adapter": "fake", "model_id": "fake:1", "tasks": self._tasks}

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy"}

    def analyze_image(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def analyze_video(self, asset: MediaAsset, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        return None


def test_route_selects_capable_adapter() -> None:
    router = DefaultTaskRouter(
        {
            "ollama": _FakeAdapter(["image.analyze"]),
            "transformers": _FakeAdapter(["visual_question"]),
        }
    )
    request = AnalysisRequest(task="image.analyze", asset_ref=MediaAsset().asset_id)
    assert router.route(request) == "ollama"


def test_route_visual_question() -> None:
    router = DefaultTaskRouter(
        {
            "ollama": _FakeAdapter(["image.analyze"]),
            "transformers": _FakeAdapter(["visual_question"]),
        }
    )
    request = AnalysisRequest(task="visual_question", asset_ref=MediaAsset().asset_id)
    assert router.route(request) == "transformers"


def test_route_unsupported_task_raises() -> None:
    router = DefaultTaskRouter({"ollama": _FakeAdapter(["image.analyze"])})
    request = AnalysisRequest(task="video.analyze", asset_ref=MediaAsset().asset_id)
    with pytest.raises(UnsupportedTaskError) as exc_info:
        router.route(request)
    assert exc_info.value.code == "TASK_UNSUPPORTED"


def test_supports_known_and_unknown_tasks() -> None:
    router = DefaultTaskRouter({"ollama": _FakeAdapter(["image.analyze"])})
    assert router.supports("image.analyze") is True
    assert router.supports("video.analyze") is False
