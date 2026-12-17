"""Native PDF ingestion using PyMuPDF (fitz).

Provides metadata, page-level text with coordinates, image references,
and page classification (digital/scanned/mixed/uncertain) without
requiring rasterization.
"""

from __future__ import annotations

import os
from typing import Any

import pymupdf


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

    def ingest(self, path: str, page_range: str | None = None) -> dict[str, Any]:
        if not path or not os.path.exists(path):
            raise FileNotFoundError(f"PDF not found: {path}")

        doc = pymupdf.open(path)
        try:
            total = len(doc)
            indices = _parse_page_range(page_range, total)

            pages: list[dict[str, Any]] = []
            for idx in indices:
                page = doc[idx]
                text = page.get_text("text")
                blocks = page.get_text("dict").get("blocks", [])
                text_spans: list[dict[str, Any]] = []
                for block in blocks:
                    if block.get("type") != 0:
                        continue
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            t = (span.get("text") or "").strip()
                            if not t:
                                continue
                            bbox = span.get("bbox", (0, 0, 0, 0))
                            text_spans.append(
                                {
                                    "text": t,
                                    "bbox": [float(v) for v in bbox],
                                    "font": span.get("font"),
                                    "size": span.get("size"),
                                    "coordinate_space": "pdf_points",
                                }
                            )

                images = [img[0] for img in page.get_images(full=True)]
                drawings = page.get_drawings()
                page_type = self._classify_page(text, images, drawings)

                pages.append(
                    {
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
                )

            return {
                "path": str(path),
                "metadata": dict(doc.metadata or {}),
                "page_count": total,
                "selected_pages": [p["page_number"] for p in pages],
                "pages": pages,
            }
        finally:
            doc.close()

    @staticmethod
    def _image_area_ratio(page: Any) -> float:
        """Fraction of the page covered by embedded images (clipped, capped at 1).

        Used as a deterministic signal for VLM selection: pages dominated by
        photographs/charts need visual interpretation; text-only pages do not.
        """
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
