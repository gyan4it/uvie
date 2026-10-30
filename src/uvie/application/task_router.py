"""Task router: resolves requested tasks to capable model adapters.

Selects an adapter by capability, never by marketing name. Raises a typed
error when no configured adapter can handle the requested task.
"""

from __future__ import annotations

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


class DefaultTaskRouter(TaskRouter):
    """Route analysis requests to the first adapter declaring the task."""

    def __init__(self, adapters: dict[str, VisionModelAdapter]) -> None:
        self._adapters = adapters

    def route(self, request: AnalysisRequest) -> str:
        for name, adapter in self._adapters.items():
            capabilities = adapter.capabilities()
            tasks = capabilities.get("tasks", [])
            if request.task in tasks:
                return name
        raise UnsupportedTaskError(str(request.task))

    def supports(self, task: str) -> bool:
        for adapter in self._adapters.values():
            if task in adapter.capabilities().get("tasks", []):
                return True
        return False
