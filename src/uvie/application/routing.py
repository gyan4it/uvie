"""Task routing policy and adapter selection."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from uvie.domain.errors import TASK_UNSUPPORTED, lookup_error
from uvie.domain.models import AnalysisRequest
from uvie.domain.ports import TaskRouter, VisionModelAdapter


class UnsupportedTaskError(ValueError):
    """Raised when no configured adapter supports the requested task."""

    def __init__(self, task: str) -> None:
        error = lookup_error(TASK_UNSUPPORTED.code)
        self.code = error.code
        self.message = f"No configured adapter supports task '{task}'."
        super().__init__(self.message)


@dataclass
class RoutingPolicy:
    """Map tasks to preferred adapter names."""

    task_to_adapter: dict[str, str] = field(default_factory=dict)
    fallback_to_capability_scan: bool = True


class PolicyTaskRouter(TaskRouter):
    """Route requests using an explicit policy with capability fallback."""

    def __init__(
        self,
        adapters: dict[str, VisionModelAdapter],
        policy: RoutingPolicy | None = None,
    ) -> None:
        self._adapters = adapters
        self._policy = policy or RoutingPolicy()

    def route(self, request: AnalysisRequest) -> str:
        task = str(request.task)
        preferred = self._policy.task_to_adapter.get(task)
        if preferred and preferred in self._adapters:
            return preferred
        if self._policy.fallback_to_capability_scan:
            for name, adapter in self._adapters.items():
                capabilities = adapter.capabilities()
                if task in capabilities.get("tasks", []):
                    return name
        raise UnsupportedTaskError(task)

    def supports(self, task: str) -> bool:
        if (
            task in self._policy.task_to_adapter
            and self._policy.task_to_adapter[task] in self._adapters
        ):
            return True
        if self._policy.fallback_to_capability_scan:
            for adapter in self._adapters.values():
                if task in adapter.capabilities().get("tasks", []):
                    return True
        return False

    def capabilities(self) -> dict[str, Any]:
        merged: dict[str, Any] = {"tasks": []}
        for adapter in self._adapters.values():
            for task in adapter.capabilities().get("tasks", []):
                if task not in merged["tasks"]:
                    merged["tasks"].append(task)
        return merged

    def health_check(self) -> dict[str, Any]:
        return {"status": "healthy", "adapters": list(self._adapters.keys())}

    def analyze_image(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def analyze_video(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
        raise NotImplementedError

    def close(self) -> None:
        for adapter in self._adapters.values():
            adapter.close()
