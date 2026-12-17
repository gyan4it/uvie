"""Image comparison utilities for visual QA.

Provides deterministic pixel and structural metrics. Semantic comparison is
left to the VLM layer and is not performed here.
"""

from __future__ import annotations

import os
from typing import Any

import numpy as np
from PIL import Image


class ImageComparisonError(ValueError):
    """Raised when images cannot be compared."""


class ImageComparator:
    """Compare two images using deterministic metrics."""

    def compare(
        self, source_path: str, target_path: str, method: str = "pixel_difference"
    ) -> dict[str, Any]:
        if not os.path.exists(source_path):
            raise ImageComparisonError(f"Source not found: {source_path}")
        if not os.path.exists(target_path):
            raise ImageComparisonError(f"Target not found: {target_path}")

        src_img = Image.open(source_path).convert("L")
        tgt_img = Image.open(target_path).convert("L")

        src_w, src_h = src_img.size
        tgt_w, tgt_h = tgt_img.size
        dimensions_match = src_w == tgt_w and src_h == tgt_h

        resized = False
        if not dimensions_match:
            tgt_img = tgt_img.resize((src_w, src_h), Image.Resampling.BILINEAR)
            resized = True

        src_arr = np.asarray(src_img, dtype=np.float64)
        tgt_arr = np.asarray(tgt_img, dtype=np.float64)

        diff = np.abs(src_arr - tgt_arr)
        pixel_difference = float(diff.mean() / 255.0)

        result: dict[str, Any] = {
            "method": method,
            "source_dimensions": {"width": src_w, "height": src_h},
            "target_dimensions": {"width": tgt_w, "height": tgt_h},
            "dimensions_match": dimensions_match,
            "resized_target": resized,
            "pixel_difference": round(pixel_difference, 6),
        }

        if method == "ssim":
            result["ssim"] = round(self._ssim(src_arr, tgt_arr), 6)

        return result

    @staticmethod
    def _ssim(a: np.ndarray, b: np.ndarray) -> float:
        """Compute a simple structural similarity (uniform window)."""
        # Constants for 8-bit images.
        c1 = (0.01 * 255) ** 2
        c2 = (0.03 * 255) ** 2

        mu_a = _uniform_filter(a, 11)
        mu_b = _uniform_filter(b, 11)
        sigma_a2 = _uniform_filter(a * a, 11) - mu_a * mu_a
        sigma_b2 = _uniform_filter(b * b, 11) - mu_b * mu_b
        sigma_ab = _uniform_filter(a * b, 11) - mu_a * mu_b

        numerator = (2 * mu_a * mu_b + c1) * (2 * sigma_ab + c2)
        denominator = (mu_a * mu_a + mu_b * mu_b + c1) * (sigma_a2 + sigma_b2 + c2)
        ssim_map = numerator / (denominator + 1e-12)
        return float(ssim_map.mean())


def _uniform_filter(arr: np.ndarray, size: int) -> np.ndarray:
    """Apply a uniform (box) filter using cumulative sums."""
    pad = size // 2
    padded = np.pad(arr, pad, mode="edge")
    # Cumulative sum along both axes for O(1) box filter.
    cs = np.cumsum(np.cumsum(padded, axis=0), axis=1)
    h, w = arr.shape
    out = cs[size:, size:] - cs[:-size, size:] - cs[size:, :-size] + cs[:-size, :-size]
    # Normalize by window area (handle edge windows approximately).
    out = out / (size * size)
    return out[:h, :w]
