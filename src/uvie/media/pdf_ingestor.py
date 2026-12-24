"""Native PDF ingestion using PyMuPDF (fitz).

Provides metadata, page-level text with coordinates, image references,
and page classification (digital/scanned/mixed/uncertain) without
requiring rasterization.

C1.5 adds an optional extraction bound and per-page error isolation. Existing
callers that omit ``max_pages`` retain the original behavior. ``selected_pages``
always describes the full requested range; ``pages`` contains only the pages
actually extracted, so a caller can enforce a work bound without hiding the
truncation.
"""

from __future__ import annotations

import os
from typing import Any

import pymupdf

from uvie.domain.errors import MEDIA_LIMIT_EXCEEDED


class PdfRasterLimitError(ValueError):
    """A page would exceed the configured decoded-raster pixel bound."""

    def __init__(self, message: str) -> None:
        self.code = MEDIA_LIMIT_EXCEEDED.code
        self.message = message
        self.retryable = MEDIA_LIMIT_EXCEEDED.retryable
        super().__init__(message)


def _parse_page_range(spec: str | None, total: int) -> list[int]:
    """Parse a 1-based page range spec into 0-based page indices."""
    if not spec:
        return list(range(total))
    indices: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            s = int(start) if start.strip() else 1
            e = int(end) if end.strip() else total
            for n in range(s, e + 1):
                if 1 <= n <= total:
                    indices.add(n - 1)
        else:
            n = int(part)
            if 1 <= n <= total:
                indices.add(n - 1)
    return sorted(indices)


class PdfIngestor:
    """Ingest a PDF and extract native text, coordinates, and page metadata."""

    def ingest(
        self, path: str, page_range: str | None = None, *, max_pages: int | None = None
    ) -> dict[str, Any]:
        if not path or not os.path.exists(path):
            raise FileNotFoundError(f"PDF not found: {path}")

        doc = pymupdf.open(path)
        try:
            # Encryption/password protection is document-level, not a recoverable
            # per-page extraction failure. Preserve PDF_PARSE_FAILED behavior.
            if bool(getattr(doc, "needs_pass", False)) or bool(getattr(doc, "is_encrypted", False)):
                raise ValueError("PDF is encrypted or password-protected.")
            total = len(doc)
            indices = _parse_page_range(page_range, total)
            selected_pages = [index + 1 for index in indices]
            if max_pages is not None:
                indices = indices[: max(0, int(max_pages))]

            pages: list[dict[str, Any]] = []
            for idx in indices:
                try:
                    pages.append(self._ingest_page(doc, idx))
                except Exception as exc:  # noqa: BLE001 - preserve other pages
                    pages.append(self._failed_page(doc, idx, exc))

            return {
                "path": str(path),
                "metadata": dict(doc.metadata or {}),
                "page_count": total,
                "selected_pages": selected_pages,
                "pages": pages,
            }
        finally:
            doc.close()

    def render_page(
        self,
        path: str,
        page_number: int,
        *,
        raster_dpi: int,
        output_path: str,
        max_raster_pixels: int,
    ) -> tuple[int, int]:
        """Rasterize one page to a caller-owned file with bounded allocation.

        The document and decoded pixmap are released deterministically. The
        caller owns ``output_path`` and its lifecycle; no user file is opened
        for writing by this method outside that explicit path.
        """
        scale = raster_dpi / 72.0
        doc = pymupdf.open(path)
        try:
            page = doc[page_number - 1]
            width = max(1, int(page.rect.width * scale + 0.999999))
            height = max(1, int(page.rect.height * scale + 0.999999))
            if width * height > max_raster_pixels:
                raise PdfRasterLimitError(
                    f"Page {page_number} raster has {width * height} pixels; "
                    f"limit is {max_raster_pixels}."
                )
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
            try:
                pixmap.save(output_path)
                return int(pixmap.width), int(pixmap.height)
            finally:
                del pixmap
        finally:
            doc.close()

    def _ingest_page(self, doc: Any, idx: int) -> dict[str, Any]:
        page = doc[idx]
        text = page.get_text("text")
        blocks = page.get_text("dict").get("blocks", [])
        text_spans: list[dict[str, Any]] = []
        for block in blocks:
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    value = (span.get("text") or "").strip()
                    if not value:
                        continue
                    bbox = span.get("bbox", (0, 0, 0, 0))
                    text_spans.append(
                        {
                            "text": value,
                            "bbox": [float(v) for v in bbox],
                            "font": span.get("font"),
                            "size": span.get("size"),
                            "coordinate_space": "pdf_points",
                        }
                    )

        images = [img[0] for img in page.get_images(full=True)]
        drawings = page.get_drawings()
        page_type = self._classify_page(text, images, drawings)
        return {
            "page_number": idx + 1,
            "width": float(page.rect.width),
            "height": float(page.rect.height),
            "rotation": int(page.rotation),
            "page_type": page_type,
            "native_text": text,
            "text_spans": text_spans,
            "image_count": len(images),
            "drawing_count": len(drawings),
            "image_area_ratio": self._image_area_ratio(page),
        }

    @staticmethod
    def _failed_page(doc: Any, idx: int, exc: Exception) -> dict[str, Any]:
        """Return honest per-page failure metadata without raw exception text."""
        width: float | None = None
        height: float | None = None
        rotation = 0
        try:
            rect = doc[idx].rect
            width = float(rect.width)
            height = float(rect.height)
            rotation = int(doc[idx].rotation)
        except Exception:  # noqa: BLE001, S110 - metadata unavailable
            pass
        return {
            "page_number": idx + 1,
            "width": width,
            "height": height,
            "rotation": rotation,
            "page_type": "uncertain",
            "native_text": "",
            "text_spans": [],
            "image_count": 0,
            "drawing_count": 0,
            "image_area_ratio": 0.0,
            "extraction_error": f"Native text extraction failed ({type(exc).__name__}).",
        }

    @staticmethod
    def _image_area_ratio(page: Any) -> float:
        """Fraction of the page covered by embedded images (clipped, capped at 1)."""
        try:
            page_area = float(page.rect.width * page.rect.height) or 1.0
            covered = 0.0
            for info in page.get_image_info():
                bbox = info.get("bbox")
                if not bbox:
                    continue
                x0, y0, x1, y1 = (float(v) for v in bbox)
                w = max(0.0, min(x1, page.rect.x1) - max(x0, page.rect.x0))
                h = max(0.0, min(y1, page.rect.y1) - max(y0, page.rect.y0))
                covered += w * h
            return round(min(covered / page_area, 1.0), 4)
        except Exception:  # noqa: BLE001
            return 0.0

    @staticmethod
    def _classify_page(text: str, images: list[Any], drawings: list[Any]) -> str:
        has_text = bool(text.strip())
        has_images = bool(images)
        if has_text and not has_images:
            return "digital"
        if has_text and has_images:
            return "mixed"
        if (not has_text) and has_images:
            return "scanned"
        return "uncertain"
