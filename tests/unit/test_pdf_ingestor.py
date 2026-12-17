from pathlib import Path

import fitz

from uvie.media.pdf_ingestor import PdfIngestor, _parse_page_range


def _make_pdf(path: Path, pages: int = 2) -> None:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=200, height=200)
        page.insert_text((20, 50), f"Page {i + 1} text")
    doc.save(path)
    doc.close()


def test_parse_page_range() -> None:
    assert _parse_page_range(None, 5) == [0, 1, 2, 3, 4]
    assert _parse_page_range("1-2,4", 5) == [0, 1, 3]
    assert _parse_page_range("3", 5) == [2]


def test_ingest_digital_pdf(tmp_path: Path) -> None:
    pdf_path = tmp_path / "test.pdf"
    _make_pdf(pdf_path, 2)
    ingestor = PdfIngestor()
    result = ingestor.ingest(str(pdf_path))
    assert result["page_count"] == 2
    assert len(result["pages"]) == 2
    assert result["pages"][0]["page_type"] == "digital"
    assert "Page 1 text" in result["pages"][0]["native_text"]
    assert len(result["pages"][0]["text_spans"]) >= 1
    assert result["pages"][0]["text_spans"][0]["coordinate_space"] == "pdf_points"


def test_ingest_page_range(tmp_path: Path) -> None:
    pdf_path = tmp_path / "test.pdf"
    _make_pdf(pdf_path, 3)
    ingestor = PdfIngestor()
    result = ingestor.ingest(str(pdf_path), page_range="2")
    assert result["page_count"] == 3
    assert result["selected_pages"] == [2]
    assert len(result["pages"]) == 1


def test_ingest_missing_file_raises(tmp_path: Path) -> None:
    ingestor = PdfIngestor()
    try:
        ingestor.ingest(str(tmp_path / "missing.pdf"))
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")


def test_ingest_reports_image_area_ratio(tmp_path: Path) -> None:
    from PIL import Image

    image_path = tmp_path / "page.png"
    Image.new("RGB", (400, 500), (200, 30, 30)).save(image_path)

    pdf_path = tmp_path / "image.pdf"
    doc = fitz.open()
    page = doc.new_page(width=400, height=500)
    page.insert_image(page.rect, filename=str(image_path))
    doc.save(pdf_path)
    doc.close()

    result = PdfIngestor().ingest(str(pdf_path))
    page_info = result["pages"][0]

    assert page_info["page_type"] == "scanned"
    assert page_info["image_area_ratio"] == 1.0


def test_digital_page_has_zero_image_area_ratio(tmp_path: Path) -> None:
    pdf_path = tmp_path / "test.pdf"
    _make_pdf(pdf_path, 1)

    result = PdfIngestor().ingest(str(pdf_path))

    assert result["pages"][0]["page_type"] == "digital"
    assert result["pages"][0]["image_area_ratio"] == 0.0
