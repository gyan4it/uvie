"""Unit tests for the Tesseract OCR adapter using a fake pytesseract."""

from typing import Any

import pytest

from uvie.domain.models import MediaAsset
from uvie.intelligence.ocr.tesseract_adapter import (
    AdapterUnavailableError,
    TesseractOCRAdapter,
)


class _FakeOutput:
    DICT = "dict"


class _FakePytesseract:
    """Stand-in for pytesseract returning canned image_to_data output."""

    Output = _FakeOutput

    def __init__(self, data: dict[str, list[Any]]) -> None:
        self._data = data
        self.called = False

    def image_to_data(self, path: str, lang: str, output_type: Any) -> dict[str, list[Any]]:
        self.called = True
        self.last_path = path
        self.last_lang = lang
        return self._data


class _UnavailablePytesseract:
    Output = _FakeOutput

    def image_to_data(self, *args: Any, **kwargs: Any) -> Any:
        raise AdapterUnavailableError("tesseract not installed")


def _make_adapter(monkeypatch: pytest.MonkeyPatch, pytesseract_obj: Any) -> TesseractOCRAdapter:
    import uvie.intelligence.ocr.tesseract_adapter as module

    monkeypatch.setattr(module, "_load_pytesseract", lambda: pytesseract_obj)
    return TesseractOCRAdapter(language="eng")


def test_extract_returns_text_spans_and_reading_order(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "doc.png"
    path.write_bytes(b"data")

    fake = _FakePytesseract(
        {
            "text": ["Hello", "", "World"],
            "conf": ["95.0", "-1", "88.0"],
            "left": [10, 0, 100],
            "top": [20, 0, 20],
            "width": [50, 0, 60],
            "height": [20, 0, 30],
            "block_num": [1, 0, 1],
            "par_num": [1, 0, 1],
            "line_num": [1, 0, 1],
            "word_num": [1, 0, 2],
        }
    )
    adapter = _make_adapter(monkeypatch, fake)

    asset = MediaAsset(source_name="doc.png", mime_type="image/png", storage_ref=str(path))
    result = adapter.extract(asset)

    assert fake.called is True
    assert fake.last_path == str(path)
    assert fake.last_lang == "eng"
    assert result["engine"] == "tesseract"
    assert result["language"] == "eng"
    assert result["text"] == "Hello\nWorld"
    assert len(result["spans"]) == 2
    # Reading order sorted top-to-bottom then left-to-right.
    assert result["reading_order"] == ["Hello", "World"]
    assert result["uncertain"] == []
    span = result["spans"][0]
    assert span["text"] == "Hello"
    assert span["confidence"] == 95.0
    assert span["box"] == [10, 20, 60, 40]


def test_extract_marks_uncertain_low_confidence(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "doc.png"
    path.write_bytes(b"data")

    fake = _FakePytesseract(
        {
            "text": ["clear", "blurry"],
            "conf": ["90.0", "40.0"],
            "left": [0, 10],
            "top": [0, 10],
            "width": [10, 10],
            "height": [10, 10],
            "block_num": [1, 1],
            "par_num": [1, 1],
            "line_num": [1, 1],
            "word_num": [1, 2],
        }
    )
    adapter = _make_adapter(monkeypatch, fake)

    asset = MediaAsset(source_name="doc.png", mime_type="image/png", storage_ref=str(path))
    result = adapter.extract(asset)

    assert result["uncertain"] == ["blurry"]


def test_extract_missing_storage_ref_raises(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    adapter = _make_adapter(monkeypatch, _FakePytesseract({"text": []}))
    asset = MediaAsset(source_name="missing.png", mime_type="image/png")

    with pytest.raises(ValueError):
        adapter.extract(asset)


def test_extract_unavailable_pytesseract_raises(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "doc.png"
    path.write_bytes(b"data")

    adapter = _make_adapter(monkeypatch, _UnavailablePytesseract())
    asset = MediaAsset(source_name="doc.png", mime_type="image/png", storage_ref=str(path))

    with pytest.raises(AdapterUnavailableError) as exc_info:
        adapter.extract(asset)
    assert exc_info.value.code == "ADAPTER_UNAVAILABLE"


def test_health_check_reports_availability(monkeypatch: pytest.MonkeyPatch) -> None:
    import uvie.intelligence.ocr.tesseract_adapter as module

    monkeypatch.setattr(
        module,
        "_load_pytesseract",
        lambda: _FakePytesseract({"text": []}),
    )
    adapter = TesseractOCRAdapter(language="eng")
    health = adapter.health_check()
    assert health["status"] == "healthy"
    assert health["engine"] == "tesseract"


def test_extract_includes_provenance_and_coordinate_space(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "doc.png"
    path.write_bytes(b"data")

    fake = _FakePytesseract(
        {
            "text": ["Hello"],
            "conf": ["95.0"],
            "left": [10],
            "top": [20],
            "width": [50],
            "height": [20],
            "block_num": [1],
            "par_num": [1],
            "line_num": [1],
            "word_num": [1],
        }
    )
    adapter = _make_adapter(monkeypatch, fake)

    asset = MediaAsset(source_name="doc.png", mime_type="image/png", storage_ref=str(path))
    result = adapter.extract(asset)

    assert result["coordinate_space"] == "pixel"
    assert result["engine_version"] is None  # fake has no version method
    assert result["preprocessing"] == []
    assert "provenance" in result
    assert result["provenance"]["engine"] == "tesseract"
    assert result["provenance"]["coordinate_space"] == "pixel"
    assert "lines" in result
    assert len(result["lines"]) == 1
    assert result["spans"][0]["status"] == "ocr_detected"
    assert result["spans"][0]["coordinate_space"] == "pixel"
    assert result["spans"][0]["confidence_basis"] == "tesseract"
