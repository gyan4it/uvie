"""Deterministic evaluation metric tests (P14).

These tests do NOT require a model. They validate colour accuracy, layout
box accuracy, pixel counts, and aspect ratios against synthetic images with
known ground truth using the evaluation harness metrics.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from uvie.domain.models import MediaAsset
from uvie.evaluation.harness import aspect_case, colour_case, layout_case, pixel_case
from uvie.evaluation.metrics import measure_latency_ms
from uvie.intelligence.cv import OpenCVLayoutAnalyzer, PillowColorAnalyzer

# ---------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------


def _write_solid(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> None:
    Image.new("RGB", size, color=color).save(path, format="PNG")


def _write_quadrants(path: Path, size: tuple[int, int]) -> None:
    w, h = size
    img = Image.new("RGB", size)
    colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    for y in range(h):
        for x in range(w):
            quadrant = (y >= h // 2) * 2 + (x >= w // 2)
            img.putpixel((x, y), colours[quadrant])
    img.save(path, format="PNG")


def _write_two_rects(path: Path, size: tuple[int, int]) -> None:
    """Image with two rectangles at known coordinates."""
    import cv2
    import numpy as np

    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    cv2.rectangle(img, (10, 10), (80, 40), (255, 255, 255), -1)
    cv2.rectangle(img, (110, 50), (190, 90), (255, 255, 255), -1)
    Image.fromarray(img).save(path, format="PNG")


# ---------------------------------------------------------------------------
# Colour accuracy tests
# ---------------------------------------------------------------------------


def test_colour_solid_red_accuracy(tmp_path: Path) -> None:
    path = tmp_path / "solid_red.png"
    _write_solid(path, (100, 100), (255, 0, 0))

    asset = MediaAsset(source_name="solid_red.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=8)

    case = colour_case(
        case_id="fix-colour-solid-red",
        name="Solid red colour accuracy",
        extracted_colours=result["colours"],
        expected_rgb=[(255, 0, 0)],
        tolerance=30.0,
    )
    metrics = case.fn({}, case.tolerance or {})
    assert metrics["pass"] is True
    assert metrics["mean_distance"] <= 30.0


def test_colour_quadrants_accuracy(tmp_path: Path) -> None:
    path = tmp_path / "quadrants.png"
    _write_quadrants(path, (100, 100))

    asset = MediaAsset(source_name="quadrants.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=8)

    case = colour_case(
        case_id="fix-colour-quadrants",
        name="Four-quadrant colour accuracy",
        extracted_colours=result["colours"],
        expected_rgb=[(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)],
        tolerance=30.0,
    )
    metrics = case.fn({}, case.tolerance or {})
    assert metrics["pass"] is True


# ---------------------------------------------------------------------------
# Layout box accuracy tests
# ---------------------------------------------------------------------------


def test_layout_two_rects_accuracy(tmp_path: Path) -> None:
    path = tmp_path / "two_rects.png"
    _write_two_rects(path, (200, 100))

    asset = MediaAsset(source_name="two_rects.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    expected_boxes = [[10, 10, 80, 40], [110, 50, 190, 90]]

    case = layout_case(
        case_id="fix-layout-two-rects",
        name="Two rectangles layout box accuracy",
        detected_regions=result["regions"],
        expected_boxes=expected_boxes,
        iou_threshold=0.5,
    )
    metrics = case.fn({}, case.tolerance or {})
    assert metrics["pass"] is True


# ---------------------------------------------------------------------------
# Pixel / dimension metric tests
# ---------------------------------------------------------------------------


def test_pixel_count_accuracy(tmp_path: Path) -> None:
    path = tmp_path / "pixel_count.png"
    _write_solid(path, (50, 50), (10, 20, 30))

    asset = MediaAsset(source_name="pixel_count.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=8)

    case = pixel_case(
        case_id="fix-pixel-count",
        name="Total pixel count accuracy",
        actual_pixels=result["total_pixels"],
        expected_pixels=2500,
        tolerance_pct=1.0,
    )
    metrics = case.fn({}, case.tolerance or {})
    assert metrics["pass"] is True


def test_aspect_ratio_accuracy(tmp_path: Path) -> None:
    path = tmp_path / "aspect.png"
    _write_solid(path, (200, 100), (0, 0, 255))

    with Image.open(path) as img:
        actual_size = img.size

    case = aspect_case(
        case_id="fix-aspect-ratio",
        name="Aspect ratio accuracy",
        actual_size=actual_size,
        expected_size=(200, 100),
        tolerance=0.01,
    )
    metrics = case.fn({}, case.tolerance or {})
    assert metrics["pass"] is True


# ---------------------------------------------------------------------------
# Latency measurement test
# ---------------------------------------------------------------------------


def test_latency_measurement(tmp_path: Path) -> None:
    path = tmp_path / "latency.png"
    _write_solid(path, (100, 100), (255, 0, 0))

    asset = MediaAsset(source_name="latency.png", mime_type="image/png", storage_ref=str(path))

    def _run() -> None:
        PillowColorAnalyzer().analyze(asset, palette_size=8)

    _, elapsed_ms = measure_latency_ms(_run)
    assert elapsed_ms >= 0.0
    assert elapsed_ms < 1000.0


# ---------------------------------------------------------------------------
# Peak RAM measurement test
# ---------------------------------------------------------------------------


def test_peak_rss_mb_reports_nonnegative() -> None:
    from uvie.evaluation.metrics import peak_rss_mb

    rss = peak_rss_mb()
    assert rss >= 0.0
