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
            "engine_version": result.get("engine_version"),
            "language": result.get("language"),
            "preprocessing": list(result.get("preprocessing", [])),
            "preprocessing_decision": result.get("preprocessing_decision"),
            "coordinate_transform": result.get("coordinate_transform"),
            "comparison": result.get("comparison"),
            "coordinate_space": result.get("coordinate_space", "pixel"),
            "text": result.get("text", ""),
            "spans": list(result.get("spans", [])),
            "lines": list(result.get("lines", [])),
            "reading_order": list(result.get("reading_order", [])),
            "uncertain": list(result.get("uncertain", [])),
            "provenance": result.get("provenance", {}),
        }
