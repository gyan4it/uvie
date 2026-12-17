"""Evaluation harness runner for UVIE.

Executes evaluation test cases, records metrics, and produces a structured
result record. Deterministic metrics (colour, layout, pixels) do not require
a model; real-model semantic evaluation is opt-in via the ``real_model``
marker.
"""

from __future__ import annotations

import json
import platform
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from uvie.evaluation.metrics import (
    Timer,
    aspect_ratio_accuracy,
    colour_accuracy,
    layout_box_accuracy,
    pixel_count_accuracy,
)


@dataclass
class EvalCase:
    """A single evaluation test case."""

    case_id: str
    name: str
    category: str  # "colour", "layout", "pixel", "video", "semantic"
    fn: Callable[..., Any]
    expected: dict[str, Any]
    tolerance: dict[str, Any] | None = None
    requires_model: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvalResult:
    """Result of a single evaluation case."""

    case_id: str
    name: str
    category: str
    passed: bool
    metrics: dict[str, Any]
    latency_ms: float
    requires_model: bool
    error: str | None = None
    timestamp_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass
class EvalSuiteResult:
    """Aggregate result of an evaluation suite run."""

    suite_name: str
    run_id: str
    started_utc: str
    completed_utc: str
    hardware: dict[str, Any]
    python_version: str
    results: list[EvalResult] = field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        if not self.results:
            return 0.0
        return sum(1 for r in self.results if r.passed) / len(self.results)

    @property
    def total_cases(self) -> int:
        return len(self.results)

    @property
    def passed_cases(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def total_latency_ms(self) -> float:
        return sum(r.latency_ms for r in self.results)

    def to_dict(self) -> dict[str, Any]:
        return {
            "suite_name": self.suite_name,
            "run_id": self.run_id,
            "started_utc": self.started_utc,
            "completed_utc": self.completed_utc,
            "hardware": self.hardware,
            "python_version": self.python_version,
            "pass_rate": round(self.pass_rate, 4),
            "total_cases": len(self.results),
            "passed_cases": sum(1 for r in self.results if r.passed),
            "total_latency_ms": round(self.total_latency_ms, 2),
            "results": [
                {
                    "case_id": r.case_id,
                    "name": r.name,
                    "category": r.category,
                    "passed": r.passed,
                    "metrics": r.metrics,
                    "latency_ms": round(r.latency_ms, 2),
                    "requires_model": r.requires_model,
                    "error": r.error,
                    "timestamp_utc": r.timestamp_utc,
                }
                for r in self.results
            ],
        }


class EvaluationHarness:
    """Runs evaluation cases and aggregates results."""

    def __init__(self, suite_name: str = "uvie-generation-1") -> None:
        self.suite_name = suite_name
        self._cases: list[EvalCase] = []
        self._results: list[EvalResult] = []

    def add_case(self, case: EvalCase) -> None:
        self._cases.append(case)

    def run(self, skip_model: bool = True) -> EvalSuiteResult:
        """Run all cases, skipping model-required cases when ``skip_model``."""
        import uuid

        run_id = str(uuid.uuid4())
        started = datetime.now(UTC)

        hardware = {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "memory_gb": round(_total_memory_gb(), 2),
        }

        suite = EvalSuiteResult(
            suite_name=self.suite_name,
            run_id=run_id,
            started_utc=started.isoformat(),
            completed_utc="",
            hardware=hardware,
            python_version=f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        )

        for case in self._cases:
            if case.requires_model and skip_model:
                suite.results.append(
                    EvalResult(
                        case_id=case.case_id,
                        name=case.name,
                        category=case.category,
                        passed=False,
                        metrics={"skipped": "model_not_configured"},
                        latency_ms=0.0,
                        requires_model=True,
                        error="Model not configured; skipping real-model case.",
                    )
                )
                continue

            timer = Timer()
            with timer:
                try:
                    metrics = case.fn(case.expected, case.tolerance or {})
                    passed = bool(metrics.get("pass", False))
                    error = None
                except Exception as exc:  # noqa: BLE001 - capture eval errors
                    passed = False
                    metrics = {"error": str(exc)}
                    error = str(exc)

            suite.results.append(
                EvalResult(
                    case_id=case.case_id,
                    name=case.name,
                    category=case.category,
                    passed=passed,
                    metrics=metrics,
                    latency_ms=timer.elapsed_ms,
                    requires_model=case.requires_model,
                    error=error,
                )
            )

        completed = datetime.now(UTC)
        suite.completed_utc = completed.isoformat()
        self._results = suite.results
        return suite

    def save_report(self, suite: EvalSuiteResult, path: str | Path) -> None:
        """Write the suite result as JSON to ``path``."""
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(suite.to_dict(), indent=2), encoding="utf-8")


def _total_memory_gb() -> float:
    try:
        import psutil  # type: ignore[import-untyped]

        return float(psutil.virtual_memory().total / (1024**3))
    except ImportError:
        try:
            import resource

            return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024**2))  # type: ignore[attr-defined]
        except (ImportError, AttributeError, OSError):
            return 0.0


# ---------------------------------------------------------------------------
# Case builders
# ---------------------------------------------------------------------------


def colour_case(
    case_id: str,
    name: str,
    extracted_colours: list[dict[str, Any]],
    expected_rgb: list[tuple[int, int, int]],
    tolerance: float = 30.0,
) -> EvalCase:
    def _fn(expected: dict[str, Any], tol: dict[str, Any]) -> dict[str, Any]:
        return colour_accuracy(
            extracted_colours,
            expected_rgb,
            tolerance=tol.get("colour_tolerance", tolerance),
        )

    return EvalCase(
        case_id=case_id,
        name=name,
        category="colour",
        fn=_fn,
        expected={},
        tolerance={"colour_tolerance": tolerance},
    )


def layout_case(
    case_id: str,
    name: str,
    detected_regions: list[dict[str, Any]],
    expected_boxes: list[list[float]],
    iou_threshold: float = 0.5,
) -> EvalCase:
    def _fn(expected: dict[str, Any], tol: dict[str, Any]) -> dict[str, Any]:
        return layout_box_accuracy(
            detected_regions,
            expected_boxes,
            iou_threshold=tol.get("iou_threshold", iou_threshold),
        )

    return EvalCase(
        case_id=case_id,
        name=name,
        category="layout",
        fn=_fn,
        expected={},
        tolerance={"iou_threshold": iou_threshold},
    )


def pixel_case(
    case_id: str,
    name: str,
    actual_pixels: int,
    expected_pixels: int,
    tolerance_pct: float = 1.0,
) -> EvalCase:
    def _fn(expected: dict[str, Any], tol: dict[str, Any]) -> dict[str, Any]:
        return pixel_count_accuracy(
            actual_pixels,
            expected_pixels,
            tolerance_pct=tol.get("tolerance_pct", tolerance_pct),
        )

    return EvalCase(
        case_id=case_id,
        name=name,
        category="pixel",
        fn=_fn,
        expected={},
        tolerance={"tolerance_pct": tolerance_pct},
    )


def aspect_case(
    case_id: str,
    name: str,
    actual_size: tuple[int, int],
    expected_size: tuple[int, int],
    tolerance: float = 0.01,
) -> EvalCase:
    def _fn(expected: dict[str, Any], tol: dict[str, Any]) -> dict[str, Any]:
        return aspect_ratio_accuracy(
            actual_size,
            expected_size,
            tolerance=tol.get("ratio_tolerance", tolerance),
        )

    return EvalCase(
        case_id=case_id,
        name=name,
        category="pixel",
        fn=_fn,
        expected={},
        tolerance={"ratio_tolerance": tolerance},
    )
