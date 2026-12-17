"""Phase 16.3 Workstream B evidence: build derived degraded pages and measure.

Every input page is rasterized from a *real* SET-3 page. The degraded variants
are clearly derived (dark / low-contrast / skewed / noisy / blurred) and are
labelled as such: no genuine scanner capture exists on this machine.
"""

from __future__ import annotations

import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageEnhance, ImageFilter

WS = Path(r"C:\UVIE\workspace")
OUT = Path(__file__).resolve().parent / "ocr_assets"
SET3 = WS / "SET3.pdf"

VARIANTS = ("clean", "dark", "lowcontrast", "skew", "noise", "blur")


def rasterize(page_index: int = 0, dpi: int = 150) -> Image.Image:
    doc = pymupdf.open(str(SET3))
    try:
        pix = doc[page_index].get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72))
        png = OUT / f"_src_p{page_index + 1}_{dpi}.png"
        pix.save(str(png))
    finally:
        doc.close()
    image = Image.open(png).convert("RGB")
    image.load()
    png.unlink()
    return image


def degrade(image: Image.Image, variant: str) -> Image.Image:
    if variant == "clean":
        return image.copy()
    if variant == "dark":
        return ImageEnhance.Brightness(image).enhance(0.42)
    if variant == "lowcontrast":
        # Compress the tonal range into a narrow band around mid-grey.
        return image.point(lambda v: int(150 + (v - 128) * 0.18))
    if variant == "skew":
        return image.rotate(3.5, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255))
    if variant == "noise":
        return image.filter(ImageFilter.GaussianBlur(0.6)).point(
            lambda v: max(0, min(255, v + ((v * 37) % 23) - 11))
        )
    if variant == "blur":
        return image.filter(ImageFilter.GaussianBlur(1.8))
    raise ValueError(variant)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []
    for page_index in (0, 3):
        base = rasterize(page_index)
        for variant in VARIANTS:
            image = degrade(base, variant)
            path = OUT / f"set3_p{page_index + 1}_{variant}.png"
            image.save(path)
            records.append(
                {
                    "file": path.name,
                    "page": page_index + 1,
                    "variant": variant,
                    "width": image.size[0],
                    "height": image.size[1],
                    "derived": True,
                    "note": "rasterized from a real SET-3 page, then degraded in memory",
                }
            )
            image.close()
        base.close()
    (OUT / "manifest.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"wrote {len(records)} assets to {OUT}")


if __name__ == "__main__":
    main()
