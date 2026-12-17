"""Tests for Phase 16.3 Workstream D — deadline visibility and cancellation.

The spec's decisive requirement is honesty: cancellation is *not* supported by
a synchronous ``httpx.Client.post``, so nothing may simulate it. These tests
lock in three facts measured from the real handler:

* the result states that cancellation is unsupported, and why;
* a deadline overrun is attributable to the page that caused it, in
  milliseconds, not just a boolean;
* pages completed before the deadline keep their evidence.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from PIL import Image, ImageDraw

from uvie.adapters.mcp.tools import ToolRegistry


class _FakeResult:
    request_id = "00000000-0000-0000-0000-0000000000d1"
    api_version = "v2"
    task = "image.analyze"
    summary = "A page with a chart."
    findings: list[Any] = []
    evidence: list[Any] = []
    measurements: dict[str, Any] = {}
    limitations: list[Any] = []
    model = None
    timing_ms: dict[str, Any] = {}


class _FakeImageService:
    """VLM stand-in; ``delay_s`` makes a request behave like an in-flight one."""

    def __init__(self, delay_s: float = 0.0, fail: bool = False) -> None:
        self.calls: list[Any] = []
        self.delay_s = delay_s
        self.fail = fail

    def analyze(self, request: Any, asset: Any) -> Any:
        self.calls.append(asset)
        if self.delay_s:
            time.sleep(self.delay_s)
        if self.fail:
            raise RuntimeError("VLM unavailable")
        return _FakeResult()


class _FakeColorService:
    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        return {"algorithm": "median-cut", "colours": [{"hex": "#ff0000", "pct": 100}]}


class _FakeDocumentService:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[Any] = []
        self.fail = fail

    def read_document(self, asset: Any) -> dict[str, Any]:
        self.calls.append(asset)
        if self.fail:
            raise RuntimeError("OCR failed")
        return {
            "engine": "tesseract",
            "text": "ocr text",
            "spans": [
                {
                    "text": "ocr text",
                    "bbox": {"x_min": 1.0, "y_min": 2.0, "x_max": 30.0, "y_max": 12.0},
                }
            ],
        }


def _registry(image_service: Any, root: Path) -> ToolRegistry:
    return ToolRegistry(
        image_service=image_service,
        color_service=_FakeColorService(),
        document_service=_FakeDocumentService(),
        allowed_roots=[str(root)],
    )


def _colourful_image(path: Path, size: tuple[int, int] = (600, 700)) -> Path:
    img = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(img)
    for i in range(40):
        x0 = (i * 37) % (size[0] - 60)
        y0 = (i * 53) % (size[1] - 60)
        x1 = min(x0 + 40 + (i % 7) * 24, size[0])
        y1 = min(y0 + 40 + (i % 5) * 28, size[1])
        draw.rectangle(
            [x0, y0, x1, y1],
            fill=((i * 67) % 256, (i * 131) % 256, (i * 197) % 256),
            outline=(0, 0, 0),
        )
    img.save(path)
    return path


def _mixed_pdf(path: Path, image: Path, pages: int) -> Path:
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Mixed page {n + 1}: native text plus an image.")
        page.insert_image(pymupdf.Rect(72, 120, 400, 500), filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


def _multi_page_pdf(path: Path, image: Path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Page one is digital with native text only.")
    page = doc.new_page()
    page.insert_image(page.rect, filename=str(image))
    page = doc.new_page()
    page.insert_text((72, 72), "Page three is mixed: text and an image.")
    page.insert_image(pymupdf.Rect(72, 120, 400, 500), filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def workdir(tmp_path: Path) -> Path:
    d = tmp_path / "docs"
    d.mkdir()
    return d


@pytest.fixture()
def image_file(tmp_path: Path) -> Path:
    return _colourful_image(tmp_path / "chart.png")


# --------------------------------------------------------------------------
# Cancellation: reported as unsupported, never simulated
# --------------------------------------------------------------------------


def test_cancellation_is_reported_as_unsupported_with_a_reason(
    workdir: Path, image_file: Path
) -> None:
    path = _multi_page_pdf(workdir / "cancel.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path)}
    )["result"]

    resource = result["resource"]
    assert resource["cancellation_supported"] is False
    cancellation = resource["cancellation"]
    assert cancellation["supported"] is False
    assert cancellation["simulated"] is False
    # The investigation is evidence, not a claim: name what was inspected.
    assert any("httpx.Client.post" in item for item in cancellation["inspected"])
    assert any("httpx.Timeout" in item for item in cancellation["inspected"])
    assert "no in-flight interrupt" in cancellation["reason"]
    assert cancellation["partial_results_preserved"] is True
    assert cancellation["bound"]


def test_no_page_is_ever_claimed_as_cancelled(workdir: Path, image_file: Path) -> None:
    path = _multi_page_pdf(workdir / "no-cancel.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.0}
    )["result"]

    statuses = {page["status"] for page in result["pages"]}
    assert "cancelled" not in statuses
    assert "cancelled" not in str(result["resource"]["deadline"])


# --------------------------------------------------------------------------
# Overrun attribution
# --------------------------------------------------------------------------


def test_overrun_is_attributed_to_the_page_that_caused_it(workdir: Path, image_file: Path) -> None:
    path = _mixed_pdf(workdir / "overrun.pdf", image_file, pages=3)
    delay = 0.12
    registry = _registry(_FakeImageService(delay_s=delay), workdir)

    result = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.02})[
        "result"
    ]

    deadline = result["resource"]["deadline"]
    assert deadline["enabled"] is True
    assert deadline["enforced_at"] == "page boundary"
    assert deadline["overrun_ms"] > 0
    assert deadline["overrun_pages"], deadline
    # The first page owns the whole delay, so it is the attributed page.
    assert deadline["overrun_pages"][0]["page_number"] == 1
    consequence = deadline["overrun_pages"][0]
    assert consequence["page_processing_ms"] >= delay * 1000 * 0.9
    assert consequence["overrun_ms"] > 0
    assert "in-flight" in (deadline["cause"] or "")
    assert result["resource"]["timeout_triggered"] is True
    assert result["resource"]["deadline_exceeded"] is True


def test_every_processed_page_reports_the_budget_left_before_it(
    workdir: Path, image_file: Path
) -> None:
    path = _multi_page_pdf(workdir / "budget.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 600.0}
    )["result"]

    remaining = [page["timing_ms"]["budget_remaining_before_ms"] for page in result["pages"]]
    assert all(value is not None for value in remaining)
    assert remaining == sorted(remaining, reverse=True), remaining
    assert all(value > 0 for value in remaining)
    assert all(page["timing_ms"]["crossed_deadline"] is False for page in result["pages"])
    assert result["resource"]["deadline"]["overrun_pages"] == []


def test_skipped_pages_record_that_they_never_started(workdir: Path, image_file: Path) -> None:
    path = _multi_page_pdf(workdir / "skip.pdf", image_file)
    result = _registry(_FakeImageService(delay_s=0.08), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.02}
    )["result"]

    assert result["skipped_pages"] == [2, 3]
    for page in result["pages"][1:]:
        assert page["processing_profile"] == "skipped_timeout"
        assert page["timing_ms"]["skipped_before_start"] is True
        assert page["timing_ms"]["page_processing_ms"] == 0.0
        # The budget was already spent, so the remaining value is negative.
        assert page["timing_ms"]["budget_remaining_before_ms"] < 0


def test_skipped_pages_report_no_remaining_budget_when_the_deadline_is_disabled(
    workdir: Path, image_file: Path
) -> None:
    path = _multi_page_pdf(workdir / "skip-disabled.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.0}
    )["result"]

    assert result["resource"]["deadline"]["enabled"] is False
    for page in result["pages"][1:]:
        assert page["timing_ms"]["skipped_before_start"] is True
        assert page["timing_ms"]["budget_remaining_before_ms"] is None


def test_completed_pages_keep_their_evidence_when_the_deadline_hits(
    workdir: Path, image_file: Path
) -> None:
    path = _multi_page_pdf(workdir / "preserve.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.0}
    )["result"]

    first = result["pages"][0]
    assert first["status"] == "completed"
    assert first["classification"] == "digital"
    assert first["native_text"].startswith("Page one is digital")
    assert first["text_blocks"], "completed page must retain its text evidence"
    assert result["overall_status"] == "partial"
    assert any("overrun" in warning for warning in result["warnings"])


def test_disabled_deadline_is_reported_as_disabled(workdir: Path, image_file: Path) -> None:
    """``total_timeout_s: 0`` disables the deadline but keeps the 16.2 contract."""
    path = _multi_page_pdf(workdir / "disabled.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.0}
    )["result"]

    assert result["resource"]["deadline"]["enabled"] is False
    # Pre-existing behaviour, unchanged: an elapsed time above the budget still
    # triggers the skip and is still reported under the old keys.
    assert result["resource"]["total_timeout_s"] == 0.0
    assert result["resource"]["timeout_triggered"] is True


def test_backward_compatible_keys_survive(workdir: Path, image_file: Path) -> None:
    path = _multi_page_pdf(workdir / "compat.pdf", image_file)
    result = _registry(_FakeImageService(), workdir).call_tool(
        "uvie_analyze_pdf", {"source": str(path)}
    )["result"]

    resource = result["resource"]
    for key in (
        "sequential",
        "max_pages",
        "raster_dpi",
        "max_tiles",
        "total_timeout_s",
        "timeout_triggered",
        "deadline_exceeded",
        "deadline_overrun_ms",
        "cancellation_supported",
        "temp_files_created",
        "temp_files_cleaned",
    ):
        assert key in resource, key
    assert resource["sequential"] is True
    assert resource["cancellation_supported"] is False
