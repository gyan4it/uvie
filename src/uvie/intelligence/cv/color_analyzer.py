"""Deterministic colour palette extraction via Pillow median-cut quantisation.

Computes colours over all decoded pixels (no sampling). Alpha is composited
onto a configurable background before quantisation so transparent pixels
contribute to the palette. No semantic colour names are produced.
"""

from __future__ import annotations

import colorsys
import os
from typing import Any, cast

from PIL import Image

from uvie.domain.models import MediaAsset
from uvie.domain.ports import ColorAnalyzer

_MEDIANCUT = getattr(Image, "MEDIANCUT", 1)


class PillowColorAnalyzer(ColorAnalyzer):
    """Deterministic colour palette extraction using Pillow quantisation."""

    def __init__(self, background: tuple[int, int, int] = (255, 255, 255)) -> None:
        self._background = background

    def analyze(self, asset: MediaAsset, palette_size: int) -> dict[str, Any]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        palette_size = max(1, min(palette_size, 256))

        img: Image.Image = Image.open(asset.storage_ref)
        img.load()
        width, height = img.size
        total_pixels = width * height

        # Composite alpha onto a background so transparent pixels contribute.
        if img.mode in ("RGBA", "LA", "PA"):
            background = Image.new("RGB", img.size, self._background)
            if img.mode == "PA":
                img = img.convert("RGBA")
            background.paste(img, mask=img.split()[-1])
            img = background
        else:
            img = img.convert("RGB")

        quantized = img.quantize(colors=palette_size, method=_MEDIANCUT)
        palette_flat = quantized.getpalette() or []
        palette_rgb: list[tuple[int, int, int]] = [
            (palette_flat[i], palette_flat[i + 1], palette_flat[i + 2])
            for i in range(0, len(palette_flat), 3)
        ]
        color_counts = quantized.getcolors(maxcolors=total_pixels) or []

        colours: list[dict[str, Any]] = []
        for entry in color_counts:
            count = cast(int, entry[0])
            palette_index = cast(int, entry[1])
            rgb = palette_rgb[palette_index]
            hex_value = "#{:02x}{:02x}{:02x}".format(*rgb)
            h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
            colours.append(
                {
                    "rgb": list(rgb),
                    "hex": hex_value,
                    "hsv": [round(h, 6), round(s, 6), round(v, 6)],
                    "pixel_share": round(count / total_pixels, 6),
                }
            )

        colours.sort(key=lambda c: c["pixel_share"], reverse=True)

        return {
            "algorithm": "median-cut",
            "colour_space": "RGB",
            "sampling": "all_pixels",
            "palette_size": palette_size,
            "alpha_handling": "composite-on-background",
            "background": list(self._background),
            "total_pixels": total_pixels,
            "colours": colours,
        }
