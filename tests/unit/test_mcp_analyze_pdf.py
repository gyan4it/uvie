"""Tests for the Phase 16.2 unified PDF perception pipeline (``uvie_analyze_pdf``).

Synthetic PDFs are generated with PyMuPDF at test time — no external fixtures
and no fabricated expectations. Fake application services keep the tests
hermetic (no Ollama, no Tesseract); the deterministic geometry stage (OpenCV)
still runs on real rasterized pixels.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf
import pytest
from PIL import Image, ImageDraw

from uvie.adapters.mcp.tools import (
    ToolRegistry,
    _vlm_complexity_score,
    _vlm_page_budget,
)
from uvie.domain.errors import PATH_NOT_ALLOWED

# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------


class _FakeResult:
    request_id = "00000000-0000-0000-0000-000000000001"
    api_version = "v2"
    task = "image.analyze"
    summary = "A page with a colourful chart."
    findings: list[Any] = []
    evidence: list[Any] = []
    measurements: dict[str, Any] = {}
    limitations: list[Any] = []
    model = None
    timing_ms: dict[str, Any] = {}


class _FakeImageService:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail = fail

    def analyze(self, request: Any, asset: Any) -> Any:
        self.calls.append({"request": request, "asset": asset})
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


def _registry(
    allowed_roots: list[str],
    image_service: Any | None = None,
    document_service: Any | None = None,
) -> ToolRegistry:
    return ToolRegistry(
        image_service=image_service or _FakeImageService(),
        color_service=_FakeColorService(),
        document_service=document_service or _FakeDocumentService(),
        allowed_roots=allowed_roots,
    )


# --------------------------------------------------------------------------
# PDF fixtures (generated, not fabricated data)
# --------------------------------------------------------------------------


def _colourful_image(path: Path, size: tuple[int, int] = (600, 700)) -> Path:
    """Write a colourful synthetic raster used as a page image.

    Colours are derived deterministically from the block index (no RNG) so the
    fixture is byte-stable across runs.
    """
    img = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(img)
    for i in range(40):
        x0 = (i * 37) % (size[0] - 60)
        y0 = (i * 53) % (size[1] - 60)
        x1 = min(x0 + 40 + (i % 7) * 24, size[0])
        y1 = min(y0 + 40 + (i % 5) * 28, size[1])
        colour = ((i * 67) % 256, (i * 131) % 256, (i * 197) % 256)
        draw.rectangle([x0, y0, x1, y1], fill=colour, outline=(0, 0, 0))
    draw.text((20, 20), "CHART", fill=(0, 0, 0))
    img.save(path)
    return path


def _digital_pdf(path: Path, pages: int = 1) -> Path:
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Digital page {n + 1}")
        page.insert_text(
            (72, 100),
            "Native text extraction should provide the text channel for this page.",
        )
    doc.save(str(path))
    doc.close()
    return path


def _scanned_pdf(path: Path, image: Path, pages: int = 1) -> Path:
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page()
        page.insert_image(page.rect, filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


def _mixed_pdf(path: Path, image: Path, pages: int = 1) -> Path:
    doc = pymupdf.open()
    for n in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"Mixed page {n + 1}: native text plus an image.")
        page.insert_image(pymupdf.Rect(72, 120, 400, 500), filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


def _multipage_pdf(path: Path, image: Path) -> Path:
    doc = pymupdf.open()
    # page 1: digital
    page = doc.new_page()
    page.insert_text((72, 72), "Page one is digital with native text only.")
    # page 2: scanned (image only)
    page = doc.new_page()
    page.insert_image(page.rect, filename=str(image))
    # page 3: mixed
    page = doc.new_page()
    page.insert_text((72, 72), "Page three is mixed: text and an image.")
    page.insert_image(pymupdf.Rect(72, 120, 400, 500), filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def pdf_dir(tmp_path: Path) -> Path:
    d = tmp_path / "pdfs"
    d.mkdir()
    return d


@pytest.fixture()
def image_file(tmp_path: Path) -> Path:
    return _colourful_image(tmp_path / "chart.png")


# --------------------------------------------------------------------------
# Digital pages
# --------------------------------------------------------------------------


def test_digital_pdf_uses_native_extraction(pdf_dir: Path) -> None:
    path = _digital_pdf(pdf_dir / "digital.pdf", pages=2)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})

    assert response["status"] == "completed"
    result = response["result"]
    assert result["page_count"] == 2
    assert result["processed_pages"] == 2
    assert result["page_classifications"]["digital"] == 2
    assert result["overall_status"] == "completed"

    for page in result["pages"]:
        assert page["classification"] == "digital"
        assert page["processing_profile"] == "native_text_only"
        assert page["perception"] is None
        assert page["native_text_block_count"] > 0
        assert page["text_blocks"]
        assert all(b["source"] == "pdf_native" for b in page["text_blocks"])
        assert all(b["coordinate_space"] == "pdf_points" for b in page["text_blocks"])
        assert page["width"] > 0 and page["height"] > 0
        assert page["vlm"]["used"] is False

    # Native extraction must not call the VLM for purely digital pages.
    assert image_service.calls == []
    assert result["vlm_usage"]["pages_with_vlm"] == []


def test_large_digital_pdf_over_25_pages_preserves_order(pdf_dir: Path) -> None:
    path = _digital_pdf(pdf_dir / "large_digital.pdf", pages=30)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool(
        "uvie_analyze_pdf",
        {"source": str(path), "max_pages": 30, "max_vlm_pages": 0},
    )

    assert response["status"] == "completed"
    result = response["result"]
    assert result["page_count"] == 30
    assert result["processed_pages"] == 30
    assert [page["page_number"] for page in result["pages"]] == list(range(1, 31))
    assert result["page_classifications"]["digital"] == 30
    assert result["overall_status"] == "completed"
    assert result["failed_pages"] == []
    assert result["skipped_pages"] == []
    assert result["errors"] == []
    assert result["vlm_usage"]["budget"] == 0
    assert result["vlm_usage"]["pages_with_vlm"] == []
    assert image_service.calls == []


# --------------------------------------------------------------------------
# Scanned pages
# --------------------------------------------------------------------------


def test_scanned_pdf_uses_image_pipeline_and_ocr(pdf_dir: Path, image_file: Path) -> None:
    path = _scanned_pdf(pdf_dir / "scanned.pdf", image_file)
    image_service = _FakeImageService()
    document_service = _FakeDocumentService()
    registry = _registry(
        [str(pdf_dir)], image_service=image_service, document_service=document_service
    )

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    assert response["status"] == "completed"
    assert result["page_classifications"]["scanned"] == 1
    page = result["pages"][0]
    assert page["classification"] == "scanned"
    assert page["perception"] is not None
    assert page["perception"]["schema_version"] == "2.0"
    assert page["perception"]["regions"] is not None
    # OCR runs for scanned pages (no native text to rely on).
    assert document_service.calls
    assert page["vlm"]["used"] is True
    assert image_service.calls


# --------------------------------------------------------------------------
# Mixed pages (hybrid)
# --------------------------------------------------------------------------


def test_mixed_pdf_hybrid_processing_keeps_provenance(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "mixed.pdf", image_file)
    image_service = _FakeImageService()
    document_service = _FakeDocumentService()
    registry = _registry(
        [str(pdf_dir)], image_service=image_service, document_service=document_service
    )

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    page = response["result"]["pages"][0]

    assert page["classification"] == "mixed"
    assert page["perception"] is not None
    sources = {b["source"] for b in page["text_blocks"]}
    assert "pdf_native" in sources
    # OCR must be skipped on mixed pages: native text already covers the text
    # channel and duplicate evidence would be double-counted.
    assert document_service.calls == []
    assert page["native_text_block_count"] > 0


# --------------------------------------------------------------------------
# Multi-page aggregation
# --------------------------------------------------------------------------


def test_multipage_classifications_and_page_order(pdf_dir: Path, image_file: Path) -> None:
    path = _multipage_pdf(pdf_dir / "multi.pdf", image_file)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    assert result["page_count"] == 3
    assert result["processed_pages"] == 3
    assert [p["page_number"] for p in result["pages"]] == [1, 2, 3]
    assert result["page_classifications"] == {
        "digital": 1,
        "scanned": 1,
        "mixed": 1,
        "uncertain": 0,
    }
    assert result["pages"][0]["classification"] == "digital"
    assert result["pages"][1]["classification"] == "scanned"
    assert result["pages"][2]["classification"] == "mixed"
    for key in (
        "metadata",
        "page_count",
        "pages",
        "overall_status",
        "failed_pages",
        "skipped_pages",
        "warnings",
        "errors",
        "summary",
        "vlm_usage",
        "resource",
    ):
        assert key in result


def test_page_range_processes_only_selected_pages(pdf_dir: Path, image_file: Path) -> None:
    path = _multipage_pdf(pdf_dir / "range.pdf", image_file)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "page_range": "2"})
    result = response["result"]

    assert result["page_count"] == 3
    assert result["processed_pages"] == 1
    assert [p["page_number"] for p in result["pages"]] == [2]


def test_max_pages_bound_applied(pdf_dir: Path, image_file: Path) -> None:
    path = _multipage_pdf(pdf_dir / "bound.pdf", image_file)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "max_pages": 2})
    result = response["result"]

    assert result["processed_pages"] == 2
    assert result["page_count"] == 3
    assert any("Page limit applied" in w for w in result["warnings"])


def test_out_of_range_page_is_reported_not_crashed(pdf_dir: Path) -> None:
    path = _digital_pdf(pdf_dir / "small.pdf", pages=1)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "page_range": "99"})

    assert response["status"] == "completed"
    assert response["result"]["processed_pages"] == 0


# --------------------------------------------------------------------------
# Selective VLM routing
# --------------------------------------------------------------------------


def test_vlm_is_selective_on_multi_page_document(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "selective.pdf", image_file, pages=6)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    vlm_pages = result["vlm_usage"]["pages_with_vlm"]
    assert result["processed_pages"] == 6
    # Never every page of a multi-page document.
    assert 1 <= len(vlm_pages) < 6
    assert len(vlm_pages) == len(image_service.calls)
    assert result["vlm_usage"]["budget"] < 6


def test_explicit_budget_is_capped_below_page_count(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "budget.pdf", image_file, pages=5)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "max_vlm_pages": 99})
    result = response["result"]

    assert result["vlm_usage"]["budget"] == 4
    assert len(result["vlm_usage"]["pages_with_vlm"]) <= 4


def test_zero_budget_disables_vlm(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "nobudget.pdf", image_file, pages=2)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "max_vlm_pages": 0})
    result = response["result"]

    assert image_service.calls == []
    assert result["vlm_usage"]["pages_with_vlm"] == []
    for page in result["pages"]:
        assert page["vlm"]["used"] is False


def test_threshold_above_all_scores_skips_vlm(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "threshold.pdf", image_file, pages=2)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "vlm_threshold": 1.0})
    result = response["result"]

    assert image_service.calls == []
    assert result["vlm_usage"]["pages_with_vlm"] == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"max_pages": 0},
        {"raster_dpi": 10},
        {"raster_dpi": 900},
        {"max_tiles": 0},
        {"total_timeout_s": -1},
        {"max_vlm_pages": -1},
        {"vlm_threshold": 1.5},
        {"vlm_threshold": -0.1},
    ],
)
def test_invalid_arguments_rejected(pdf_dir: Path, arguments: dict[str, Any]) -> None:
    path = _digital_pdf(pdf_dir / "args.pdf", pages=1)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), **arguments})

    assert response["status"] == "error"
    assert response["error"]["code"] == "INVALID_ARGUMENT"


def test_question_selects_one_page_even_when_page_is_digital(pdf_dir: Path) -> None:
    path = _digital_pdf(pdf_dir / "question.pdf", pages=3)
    image_service = _FakeImageService()
    registry = _registry([str(pdf_dir)], image_service=image_service)

    response = registry.call_tool(
        "uvie_analyze_pdf",
        {"source": str(path), "question": "What does the chart show?"},
    )
    result = response["result"]

    assert len(result["vlm_usage"]["pages_with_vlm"]) == 1
    assert len(image_service.calls) == 1


def test_vlm_budget_helper_rules() -> None:
    assert _vlm_page_budget(1, None) == 1
    assert _vlm_page_budget(14, None) == 4
    assert _vlm_page_budget(14, 99) == 13
    assert _vlm_page_budget(4, 0) == 0
    assert _vlm_page_budget(4, 2) == 2


def test_complexity_score_is_bounded_and_monotonic() -> None:
    low = _vlm_complexity_score(
        {"colourfulness": 0.0, "edge_density": 0.0},
        image_area_ratio=0.0,
        drawing_count=0,
        text_length=2000,
    )
    high = _vlm_complexity_score(
        {"colourfulness": 40.0, "edge_density": 0.9},
        image_area_ratio=0.9,
        drawing_count=40,
        text_length=0,
    )
    assert 0.0 <= low <= 1.0
    assert 0.0 <= high <= 1.0
    assert high > low
    assert low < 0.45


# --------------------------------------------------------------------------
# Failure handling
# --------------------------------------------------------------------------


def test_missing_file_returns_file_not_found(pdf_dir: Path) -> None:
    registry = _registry([str(pdf_dir)])
    response = registry.call_tool("uvie_analyze_pdf", {"source": str(pdf_dir / "nope.pdf")})
    assert response["status"] == "error"
    assert response["error"]["code"] == "FILE_NOT_FOUND"


def test_non_pdf_extension_rejected(pdf_dir: Path) -> None:
    txt = pdf_dir / "notes.txt"
    txt.write_text("not a pdf", encoding="utf-8")
    registry = _registry([str(pdf_dir)])
    response = registry.call_tool("uvie_analyze_pdf", {"source": str(txt)})
    assert response["status"] == "error"
    assert response["error"]["code"] == "INVALID_ARGUMENT"


def test_path_outside_allowed_roots_denied(tmp_path: Path) -> None:
    outside = _digital_pdf(tmp_path / "outside.pdf", pages=1)
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    registry = _registry([str(allowed)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(outside)})

    assert response["status"] == "error"
    assert response["error"]["code"] == PATH_NOT_ALLOWED.code


def test_corrupt_pdf_returns_parse_failure(pdf_dir: Path) -> None:
    corrupt = pdf_dir / "corrupt.pdf"
    corrupt.write_bytes(b"%PDF-1.7 this is not a real pdf body")
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(corrupt)})

    assert response["status"] == "error"
    assert response["error"]["code"] == "PDF_PARSE_FAILED"


def test_encrypted_pdf_handled_safely(pdf_dir: Path) -> None:
    plain = _digital_pdf(pdf_dir / "plain.pdf", pages=1)
    encrypted = pdf_dir / "encrypted.pdf"
    doc = pymupdf.open(str(plain))
    doc.save(
        str(encrypted),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()

    registry = _registry([str(pdf_dir)])
    response = registry.call_tool("uvie_analyze_pdf", {"source": str(encrypted)})

    assert response["status"] == "error"
    assert response["error"]["code"] == "PDF_PARSE_FAILED"


def test_preparation_failure_recorded_per_page(
    pdf_dir: Path, image_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _multipage_pdf(pdf_dir / "prep.pdf", image_file)

    def _boom(storage_ref: str) -> dict[str, float]:
        raise RuntimeError("raster stats unavailable")

    monkeypatch.setattr("uvie.adapters.mcp.tools._raster_complexity_signals", _boom)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    assert result["overall_status"] == "partial"
    assert result["failed_pages"] == [2, 3]
    assert result["errors"]
    assert all("page_number" in e for e in result["errors"])
    # The digital page still succeeds.
    assert result["pages"][0]["status"] == "completed"


def test_ocr_failure_does_not_destroy_page(pdf_dir: Path, image_file: Path) -> None:
    path = _scanned_pdf(pdf_dir / "ocrfail.pdf", image_file)
    registry = _registry([str(pdf_dir)], document_service=_FakeDocumentService(fail=True))

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    assert result["overall_status"] == "completed"
    page = result["pages"][0]
    assert page["status"] == "completed"
    assert page["perception"] is not None


def test_vlm_failure_does_not_destroy_page(pdf_dir: Path, image_file: Path) -> None:
    path = _mixed_pdf(pdf_dir / "vlmfail.pdf", image_file, pages=2)
    registry = _registry([str(pdf_dir)], image_service=_FakeImageService(fail=True))

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    result = response["result"]

    assert result["overall_status"] == "completed"
    for page in result["pages"]:
        assert page["perception"] is not None
        assert page["vlm"]["used"] is False


def test_document_time_budget_skips_remaining_pages(pdf_dir: Path, image_file: Path) -> None:
    path = _multipage_pdf(pdf_dir / "timeout.pdf", image_file)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path), "total_timeout_s": 0.0})
    result = response["result"]

    assert result["resource"]["timeout_triggered"] is True
    assert result["overall_status"] == "partial"
    assert result["skipped_pages"] == [2, 3]
    assert result["pages"][1]["processing_profile"] == "skipped_timeout"
    assert result["pages"][0]["status"] == "completed"


# --------------------------------------------------------------------------
# Resource safety
# --------------------------------------------------------------------------


def test_temp_files_are_cleaned_up(pdf_dir: Path, image_file: Path) -> None:
    path = _scanned_pdf(pdf_dir / "cleanup.pdf", image_file)
    registry = _registry([str(pdf_dir)])

    response = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    resource = response["result"]["resource"]

    assert resource["temp_files_created"] >= 1
    assert resource["temp_files_cleaned"] == resource["temp_files_created"]
    assert resource["sequential"] is True
    assert resource["max_tiles"] == 8
    assert resource["raster_dpi"] == 150


def test_no_temp_files_leak_into_source_directory(pdf_dir: Path, image_file: Path) -> None:
    path = _scanned_pdf(pdf_dir / "leak.pdf", image_file)
    before = {p.name for p in pdf_dir.iterdir()}
    registry = _registry([str(pdf_dir)])

    registry.call_tool("uvie_analyze_pdf", {"source": str(path)})

    assert {p.name for p in pdf_dir.iterdir()} == before


def test_source_pdf_is_not_modified(pdf_dir: Path, image_file: Path) -> None:
    path = _scanned_pdf(pdf_dir / "immutable.pdf", image_file)
    original = path.read_bytes()
    registry = _registry([str(pdf_dir)])

    registry.call_tool("uvie_analyze_pdf", {"source": str(path)})

    assert path.read_bytes() == original


# --------------------------------------------------------------------------
# Tool contract / backward compatibility
# --------------------------------------------------------------------------


def test_analyze_pdf_tool_schema_present(pdf_dir: Path) -> None:
    registry = _registry([str(pdf_dir)])
    tools = {t["name"]: t for t in registry.list_tools()}

    assert "uvie_analyze_pdf" in tools
    schema = tools["uvie_analyze_pdf"]["inputSchema"]
    assert schema["required"] == ["source"]
    for prop in (
        "source",
        "question",
        "page_range",
        "max_pages",
        "raster_dpi",
        "max_vlm_pages",
        "vlm_threshold",
        "max_tiles",
        "total_timeout_s",
    ):
        assert prop in schema["properties"]


def test_existing_tools_still_listed(pdf_dir: Path) -> None:
    registry = _registry([str(pdf_dir)])
    names = {t["name"] for t in registry.list_tools()}
    assert len(names) == 11
    assert {
        "uvie_analyze_image",
        "uvie_perceive",
        "uvie_audit_document",
        "uvie_tile_image",
    } <= names


# --------------------------------------------------------------------------
# Scoped VLM cache reuse (G-02: CacheManager for VLM calls only)
# --------------------------------------------------------------------------


def test_repeated_pdf_analysis_reuses_vlm_cache(pdf_dir: Path, image_file: Path) -> None:
    from uvie.application.cache import CacheManager
    from uvie.application.image_analysis_service import ImageAnalysisService
    from uvie.application.result_normalizer import DefaultResultNormalizer
    from uvie.domain.models import ModelObservation

    class _CacheRouter:
        def route(self, request: Any) -> str:
            return "fake"

        def supports(self, task: str) -> bool:
            return True

        def capabilities(self) -> dict[str, Any]:
            return {}

        def health_check(self) -> dict[str, Any]:
            return {"status": "healthy"}

    class _CountingAdapter:
        def __init__(self) -> None:
            self.calls = 0

        def capabilities(self) -> dict[str, Any]:
            return {"adapter": "fake", "model_id": "fake-vlm:1"}

        def health_check(self) -> dict[str, Any]:
            return {"status": "healthy"}

        def analyze_image(
            self, asset: Any, question: str, options: dict[str, Any]
        ) -> ModelObservation:
            self.calls += 1
            return ModelObservation(
                summary=f"VLM summary {self.calls}",
                model_id="fake-vlm:1",
                runtime="fake",
            )

        def analyze_video(
            self, asset: Any, question: str, options: dict[str, Any]
        ) -> ModelObservation:
            raise NotImplementedError

        def close(self) -> None:
            return None

    path = _scanned_pdf(pdf_dir / "cached.pdf", image_file)
    adapter = _CountingAdapter()
    cache = CacheManager(pdf_dir / "vlm_cache")
    image_service = ImageAnalysisService(
        _CacheRouter(),  # type: ignore[arg-type]
        DefaultResultNormalizer(),
        {"fake": adapter},  # type: ignore[dict-item]
        cache=cache,
    )
    registry = ToolRegistry(
        image_service=image_service,
        color_service=_FakeColorService(),
        document_service=_FakeDocumentService(),
        allowed_roots=[str(pdf_dir)],
    )

    first = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})
    second = registry.call_tool("uvie_analyze_pdf", {"source": str(path)})

    assert first["status"] == "completed"
    assert second["status"] == "completed"
    assert adapter.calls == 1
    first_page = first["result"]["pages"][0]
    second_page = second["result"]["pages"][0]
    assert first_page["vlm"]["used"] is True
    assert second_page["vlm"]["used"] is True
    assert first_page["perception"]["claims"] == second_page["perception"]["claims"]
    assert first_page["vlm"] == second_page["vlm"]
