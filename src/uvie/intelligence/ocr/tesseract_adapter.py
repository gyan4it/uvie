"""OCR adapter backed by pytesseract / Tesseract-OCR.

Tesseract is an optional external dependency; it is imported lazily so this
module loads even when Tesseract-OCR is not installed. When unavailable the
adapter reports itself as unhealthy and raises :class:`AdapterUnavailableError`
on extraction attempts.
"""

from __future__ import annotations

import os
from typing import Any

from uvie.domain.errors import ADAPTER_UNAVAILABLE, lookup_error
from uvie.domain.models import MediaAsset
from uvie.domain.ports import OCRAdapter


class AdapterUnavailableError(RuntimeError):
    """Raised when the OCR engine cannot be reached."""

    def __init__(self, reason: str) -> None:
        self.code = lookup_error(ADAPTER_UNAVAILABLE.code).code
        self.message = f"OCR adapter unavailable: {reason}"
        super().__init__(self.message)


class _PytesseractUnavailable:
    """Sentinel used when pytesseract is not installed."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    def image_to_data(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AdapterUnavailableError(self._reason)

    def image_to_string(self, *args: Any, **kwargs: Any) -> Any:  # pragma: no cover
        raise AdapterUnavailableError(self._reason)


def _load_pytesseract() -> Any:
    """Import pytesseract lazily, returning a sentinel when unavailable."""
    try:
        import pytesseract  # type: ignore[import-not-found]

        return pytesseract
    except ImportError:
        return _PytesseractUnavailable(
            "pytesseract is not installed; install pytesseract and the "
            "Tesseract-OCR binary to enable OCR."
        )


class TesseractOCRAdapter(OCRAdapter):
    """Tesseract-OCR backed document/text extraction adapter."""

    def __init__(self, language: str = "eng") -> None:
        self._language = language
        self._pytesseract = _load_pytesseract()

    def extract(self, asset: MediaAsset) -> dict[str, Any]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        if isinstance(self._pytesseract, _PytesseractUnavailable):
            raise AdapterUnavailableError(self._pytesseract._reason)

        try:
            data = self._pytesseract.image_to_data(
                asset.storage_ref, lang=self._language, output_type=self._pytesseract.Output.DICT
            )
        except Exception as exc:  # noqa: BLE001 - wrap engine failures
            raise AdapterUnavailableError(f"Tesseract extraction failed: {exc}") from exc

        spans: list[dict[str, Any]] = []
        full_text_parts: list[str] = []
        for i in range(len(data.get("text", []))):
            text = (data.get("text", [])[i] or "").strip()
            if not text:
                continue
            conf = float(data.get("conf", [])[i] or -1)
            spans.append(
                {
                    "text": text,
                    "confidence": conf if conf >= 0 else None,
                    "box": [
                        int(data["left"][i]),
                        int(data["top"][i]),
                        int(data["left"][i]) + int(data["width"][i]),
                        int(data["top"][i]) + int(data["height"][i]),
                    ],
                    "block": int(data.get("block_num", [0])[i] or 0),
                    "paragraph": int(data.get("par_num", [0])[i] or 0),
                    "line": int(data.get("line_num", [0])[i] or 0),
                    "word": int(data.get("word_num", [0])[i] or 0),
                }
            )
            full_text_parts.append(text)

        # Sort spans into reading order: top-to-bottom, then left-to-right.
        spans.sort(key=lambda s: (s["box"][1], s["box"][0]))

        return {
            "engine": "tesseract",
            "language": self._language,
            "text": "\n".join(full_text_parts),
            "spans": spans,
            "reading_order": [span["text"] for span in spans],
            "uncertain": [s["text"] for s in spans if (s["confidence"] or 0) < 60],
        }

    def capabilities(self) -> dict[str, Any]:
        return {
            "adapter": "tesseract",
            "engine": "tesseract",
            "language": self._language,
            "available": not isinstance(self._pytesseract, _PytesseractUnavailable),
        }

    def health_check(self) -> dict[str, Any]:
        return {
            "status": "healthy"
            if not isinstance(self._pytesseract, _PytesseractUnavailable)
            else "unavailable",
            "adapter": "tesseract",
            "engine": "tesseract",
            "language": self._language,
        }

    def close(self) -> None:
        return None
