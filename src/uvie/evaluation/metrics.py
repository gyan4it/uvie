"""Deterministic evaluation metrics for UVIE.

All metrics are computable without a model: colour accuracy, layout box
IoU, pixel/total-pixel checks, latency and peak-RAM measurement. These are
the metrics used by the P14 evaluation harness for Generation 1.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from typing import Any

# ---------------------------------------------------------------------------
# Latency / timing
# ---------------------------------------------------------------------------


class Timer:
    """Context manager that records elapsed wall time in milliseconds."""

    def __init__(self) -> None:
        self.elapsed_ms: float = 0.0
        self._start: float | None = None

    def __enter__(self) -> Timer:
        self._start = time.perf_counter()
        return self

    def __exit__(self, *args: object) -> None:
        if self._start is not None:
            self.elapsed_ms = (time.perf_counter() - self._start) * 1000.0


def measure_latency_ms(func: Callable[..., Any], *args: Any, **kwargs: Any) -> tuple[Any, float]:
    """Run ``func`` and return ``(result, elapsed_ms)``."""
    timer = Timer()
    with timer:
        result = func(*args, **kwargs)
    return result, timer.elapsed_ms


# ---------------------------------------------------------------------------
# Peak RAM
# ---------------------------------------------------------------------------


def peak_rss_mb() -> float:
    """Return peak resident set size in MB (best effort, platform dependent)."""
    try:
        import psutil  # type: ignore[import-untyped]

        process = psutil.Process(os.getpid())
        return float(process.memory_info().rss / (1024 * 1024))
    except ImportError:
        pass
    try:
        import resource

        return float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0)  # type: ignore[attr-defined]
    except (ImportError, AttributeError, OSError):  # pragma: no cover - Windows
        return 0.0


# ---------------------------------------------------------------------------
# Colour metrics
# ---------------------------------------------------------------------------


def rgb_distance(rgb_a: list[int], rgb_b: list[int]) -> float:
    """Euclidean distance between two RGB triples in [0, 255]^3."""
    return float(
        ((rgb_a[0] - rgb_b[0]) ** 2 + (rgb_a[1] - rgb_b[1]) ** 2 + (rgb_a[2] - rgb_b[2]) ** 2)
        ** 0.5
    )


def colour_accuracy(
    extracted: list[dict[str, Any]],
    expected: list[tuple[int, int, int]],
    tolerance: float = 30.0,
) -> dict[str, Any]:
    """Compare extracted palette colours against expected ground truth.

    Matches each expected colour to the nearest extracted colour by RGB
    distance. Returns per-colour errors and aggregate pass/fail.
    """
    extracted_rgb = [c["rgb"] for c in extracted]
    per_colour: list[dict[str, Any]] = []
    for expected_rgb in expected:
        if not extracted_rgb:
            per_colour.append(
                {
                    "expected": list(expected_rgb),
                    "matched": None,
                    "distance": None,
                    "pass": False,
                }
            )
            continue
        distances = [rgb_distance(list(expected_rgb), er) for er in extracted_rgb]
        best_idx = min(range(len(distances)), key=lambda i: distances[i])
        best_distance = distances[best_idx]
        per_colour.append(
            {
                "expected": list(expected_rgb),
                "matched": extracted_rgb[best_idx],
                "distance": round(best_distance, 2),
                "pass": best_distance <= tolerance,
            }
        )

    all_pass = all(pc["pass"] for pc in per_colour)
    return {
        "pass": all_pass,
        "tolerance": tolerance,
        "per_colour": per_colour,
        "mean_distance": round(
            sum(pc["distance"] for pc in per_colour if pc["distance"] is not None)
            / max(1, len([pc for pc in per_colour if pc["distance"] is not None])),
            2,
        ),
    }


# ---------------------------------------------------------------------------
# Layout / box metrics
# ---------------------------------------------------------------------------


def iou(box_a: list[float], box_b: list[float]) -> float:
    """Intersection-over-union for two [x_min, y_min, x_max, y_max] boxes."""
    x_min = max(box_a[0], box_b[0])
    y_min = max(box_a[1], box_b[1])
    x_max = min(box_a[2], box_b[2])
    y_max = min(box_a[3], box_b[3])

    inter_w = max(0.0, x_max - x_min)
    inter_h = max(0.0, y_max - y_min)
    inter = inter_w * inter_h

    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    union = area_a + area_b - inter

    if union <= 0:
        return 0.0
    return float(inter / union)


def layout_box_accuracy(
    detected: list[dict[str, Any]],
    expected: list[list[float]],
    iou_threshold: float = 0.5,
) -> dict[str, Any]:
    """Compare detected layout regions against expected boxes using IoU.

    Each expected box is matched to the detected box with highest IoU.
    Returns per-box IoU and aggregate pass/fail.
    """
    detected_boxes = [r["box"] for r in detected]
    per_box: list[dict[str, Any]] = []
    for expected_box in expected:
        if not detected_boxes:
            per_box.append(
                {
                    "expected": expected_box,
                    "matched": None,
                    "iou": 0.0,
                    "pass": False,
                }
            )
            continue
        ious = [iou(expected_box, db) for db in detected_boxes]
        best_idx = max(range(len(ious)), key=lambda i: ious[i])
        best_iou = ious[best_idx]
        per_box.append(
            {
                "expected": expected_box,
                "matched": detected_boxes[best_idx],
                "iou": round(best_iou, 4),
                "pass": best_iou >= iou_threshold,
            }
        )

    all_pass = all(pb["pass"] for pb in per_box)
    return {
        "pass": all_pass,
        "iou_threshold": iou_threshold,
        "per_box": per_box,
        "mean_iou": round(sum(pb["iou"] for pb in per_box) / max(1, len(per_box)), 4),
    }


# ---------------------------------------------------------------------------
# Pixel / dimension metrics
# ---------------------------------------------------------------------------


def pixel_count_accuracy(actual: int, expected: int, tolerance_pct: float = 1.0) -> dict[str, Any]:
    """Check that actual pixel count is within tolerance of expected."""
    if expected <= 0:
        return {"pass": actual == 0, "actual": actual, "expected": expected}
    error_pct = abs(actual - expected) / expected * 100.0
    return {
        "pass": error_pct <= tolerance_pct,
        "actual": actual,
        "expected": expected,
        "error_pct": round(error_pct, 2),
        "tolerance_pct": tolerance_pct,
    }


def aspect_ratio_accuracy(
    actual: tuple[int, int], expected: tuple[int, int], tolerance: float = 0.01
) -> dict[str, Any]:
    """Check that actual aspect ratio is within tolerance of expected."""
    aw, ah = actual
    ew, eh = expected
    if ah == 0 or eh == 0:
        return {"pass": False, "actual_ratio": None, "expected_ratio": None}
    actual_ratio = aw / ah
    expected_ratio = ew / eh
    error = abs(actual_ratio - expected_ratio)
    return {
        "pass": error <= tolerance,
        "actual_ratio": round(actual_ratio, 4),
        "expected_ratio": round(expected_ratio, 4),
        "error": round(error, 4),
        "tolerance": tolerance,
    }
