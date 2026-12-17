"""Lightweight image-quality analysis (heuristic).

All metrics are labeled as heuristic estimates. No universal pass/fail
thresholds are enforced; recommendations are advisory.
"""

from __future__ import annotations

import os
from typing import Any

import cv2
import numpy as np

from uvie.domain.models import MediaAsset


class ImageQualityAnalyzer:
    """Compute lightweight, heuristic image-quality metrics."""

    def analyze(self, asset: MediaAsset) -> dict[str, Any]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        img = cv2.imread(asset.storage_ref, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Cannot decode image: {asset.storage_ref}")

        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Blur estimate: variance of Laplacian (higher = sharper).
        laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

        # Brightness and contrast.
        brightness = float(gray.mean())
        contrast = float(gray.std())

        # Noise estimate: std of a high-pass (Laplacian) residual.
        noise_estimate = float(np.std(cv2.Laplacian(gray, cv2.CV_64F)))

        # Skew estimate via minAreaRect of foreground pixels.
        coords = cv2.findNonZero(cv2.threshold(gray, 1, 255, cv2.THRESH_BINARY)[1])
        skew = 0.0
        if coords is not None and len(coords) > 10:
            rect = cv2.minAreaRect(coords)
            angle = rect[2]
            if angle < -45:
                angle += 90
            skew = round(float(angle), 2)

        # Compression-artifact proxy: mean absolute difference between
        # adjacent 8x8 block boundaries (higher = more blockiness).
        blockiness = self._blockiness(gray)

        # Text-readability proxy: edge density (Canny).
        edges = cv2.Canny(gray, 50, 150)
        edge_density = (
            float(cv2.countNonZero(edges) / (width * height)) if (width * height) else 0.0
        )

        recommendations: list[str] = []
        if laplacian_var < 50:
            recommendations.append("Image may be blurry; consider a sharper scan.")
        if brightness < 60:
            recommendations.append("Image is dark; consider increasing brightness.")
        # Only flag overexposure when brightness is high AND contrast is low.
        # White document pages have high brightness but also high contrast.
        if brightness > 200 and contrast < 30:
            recommendations.append("Image is very bright; may be overexposed.")
        if contrast < 30:
            recommendations.append("Low contrast; consider contrast enhancement.")
        if skew and abs(skew) > 2:
            recommendations.append(f"Possible skew ({skew} deg); consider deskewing.")
        if blockiness > 8:
            recommendations.append("Possible compression artifacts; use a higher-quality source.")
        if edge_density < 0.02:
            recommendations.append("Low edge density; may be blank or very low detail.")

        return {
            "method": "heuristic_opencv",
            "dimensions": {"width": width, "height": height},
            "aspect_ratio": round(width / height, 4) if height else None,
            "blur_laplacian_variance": round(laplacian_var, 2),
            "brightness_mean": round(brightness, 2),
            "contrast_std": round(contrast, 2),
            "noise_estimate": round(noise_estimate, 2),
            "skew_angle_degrees": skew,
            "blockiness_proxy": round(blockiness, 2),
            "text_readability_proxy": round(edge_density, 4),
            "recommendations": recommendations,
            "note": "All metrics are heuristic estimates, not calibrated quality scores.",
        }

    @staticmethod
    def _blockiness(gray: Any) -> float:
        h, w = gray.shape
        if h < 16 or w < 16:
            return 0.0
        # Difference between 8x8 block boundaries and interior.
        if w > 8:
            v1 = gray[:, 7::8]
            v2 = gray[:, 8::8]
            n = min(v1.shape[1], v2.shape[1])
            vertical = np.abs(v1[:, :n].astype(np.int16) - v2[:, :n].astype(np.int16))
        else:
            vertical = np.array([0])
        if h > 8:
            h1 = gray[7::8, :]
            h2 = gray[8::8, :]
            n = min(h1.shape[0], h2.shape[0])
            horizontal = np.abs(h1[:n, :].astype(np.int16) - h2[:n, :].astype(np.int16))
        else:
            horizontal = np.array([0])
        v = float(vertical.mean()) if vertical.size else 0.0
        hh = float(horizontal.mean()) if horizontal.size else 0.0
        return (v + hh) / 2.0
