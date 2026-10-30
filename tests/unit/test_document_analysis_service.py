"""Unit tests for the document analysis application service."""

from typing import Any

from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.domain.models import MediaAsset
from uvie.domain.ports import OCRAdapter


class _FakeOCRAdapter(OCRAdapter):
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result
        self.called = False
        self.last_asset: MediaAsset | None = None

    def extract(self, asset: MediaAsset) -> dict[str, Any]:
        self.called = True
        self.last_asset = asset
        return dict(self._result)

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


def test_read_document_returns_normalized_output(tmp_path) -> None:
    expected = {
        "engine": "tesseract",
        "language": "eng",
        "text": "Invoice #1234\nTotal: 42.00",
        "spans": [{"text": "Invoice #1234", "box": [0, 0, 100, 20]}],
        "reading_order": ["Invoice #1234", "Total: 42.00"],
        "uncertain": ["Total: 42.00"],
    }
    adapter = _FakeOCRAdapter(expected)
    service = DocumentAnalysisService(adapter)

    path = tmp_path / "doc.png"
    path.write_bytes(b"data")
    asset = MediaAsset(source_name="doc.png", mime_type="image/png", storage_ref=str(path))

    result = service.read_document(asset)

    assert adapter.called is True
    assert adapter.last_asset is asset
    assert result["engine"] == "tesseract"
    assert result["language"] == "eng"
    assert result["text"] == "Invoice #1234\nTotal: 42.00"
    assert result["spans"] == [{"text": "Invoice #1234", "box": [0, 0, 100, 20]}]
    assert result["reading_order"] == ["Invoice #1234", "Total: 42.00"]
    assert result["uncertain"] == ["Total: 42.00"]
