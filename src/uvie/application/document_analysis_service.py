"""Document analysis application service.

Delegates OCR / document text extraction to a replaceable OCRAdapter.
Returns text spans, region boxes and reading order without silently
correcting uncertain text.
"""

from __future__ import annotations

from typing import Any

from uvie.domain.models import MediaAsset
from uvie.domain.ports import OCRAdapter


class DocumentAnalysisService:
    """Run OCR / document extraction on an image or document asset."""

    def __init__(self, ocr_adapter: OCRAdapter) -> None:
        self._ocr_adapter = ocr_adapter

    def read_document(self, asset: MediaAsset) -> dict[str, Any]:
        result = self._ocr_adapter.extract(asset)
        return {
            "engine": result.get("engine"),
            "language": result.get("language"),
            "text": result.get("text", ""),
            "spans": list(result.get("spans", [])),
            "reading_order": list(result.get("reading_order", [])),
            "uncertain": list(result.get("uncertain", [])),
        }
