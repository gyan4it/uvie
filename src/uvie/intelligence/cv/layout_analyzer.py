"""Deterministic layout and spatial analysis.

Computes candidate regions, edges, alignment cues and spacing from decoded
pixels using OpenCV. Measured geometry is reported distinctly from any
inferred UI semantics; no semantic labels are invented from pixels alone.
"""

from __future__ import annotations

import os
from typing import Any

import cv2

from uvie.domain.models import MediaAsset
from uvie.domain.ports import LayoutAnalyzer


class OpenCVLayoutAnalyzer(LayoutAnalyzer):
    """Deterministic layout analysis using OpenCV edge and contour detection."""

    def analyze(self, asset: MediaAsset) -> dict[str, Any]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        img = cv2.imread(asset.storage_ref, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Cannot decode image for layout analysis: {asset.storage_ref}")

        height, width = img.shape[:2]
        source_dimensions = {"width": width, "height": height}

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Foreground mask: any non-black pixel counts as content. Thresholding
        # the grayscale image yields closed regions for solid-color shapes.
        _, foreground = cv2.threshold(gray, 1, 255, cv2.THRESH_BINARY)

        # Candidate regions from external contours of the foreground mask,
        # bounded to reasonable sizes.
        contours, _ = cv2.findContours(foreground, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        min_region_area = max(1, (width * height) // 10000)
        regions: list[dict[str, Any]] = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            if area < min_region_area:
                continue
            regions.append(
                {
                    "region_id": len(regions),
                    "box": [int(x), int(y), int(x + w), int(y + h)],
                    "area": int(area),
                    "space": "pixel",
                    "source_dimensions": source_dimensions,
                    "semantics": "unlabeled",  # measured only; never inferred
                }
            )

        # Sort regions top-to-bottom, then left-to-right for stable ordering.
        regions.sort(key=lambda r: (r["box"][1], r["box"][0]))

        # Alignment cues: shared left/right/top/bottom edges across regions.
        alignment = self._compute_alignment(regions)

        # Spacing: gaps between horizontally and vertically adjacent regions.
        spacing = self._compute_spacing(regions, width, height)

        return {
            "coordinate_space": "pixel",
            "source_dimensions": source_dimensions,
            "region_count": len(regions),
            "regions": regions,
            "alignment": alignment,
            "spacing": spacing,
            "method": "opencv_contours",
            "note": "Boxes are measured geometry; semantics are unlabeled.",
        }

    @staticmethod
    def _compute_alignment(regions: list[dict[str, Any]]) -> dict[str, Any]:
        """Group regions sharing a left, right, top or bottom edge (within tolerance)."""
        tolerance = 4  # pixels
        groups: dict[str, list[list[int]]] = {"left": [], "right": [], "top": [], "bottom": []}
        edges = {
            "left": lambda r: r["box"][0],
            "right": lambda r: r["box"][2],
            "top": lambda r: r["box"][1],
            "bottom": lambda r: r["box"][3],
        }
        for side, getter in edges.items():
            clusters: list[list[int]] = []
            for region in regions:
                value = getter(region)
                placed = False
                for cluster in clusters:
                    if abs(value - cluster[0]) <= tolerance:
                        cluster.append(region["region_id"])
                        placed = True
                        break
                if not placed:
                    clusters.append([value, region["region_id"]])
            groups[side] = [c[1:] for c in clusters if len(c) > 2]
        return {"tolerance_pixels": tolerance, "aligned_region_groups": groups}

    @staticmethod
    def _compute_spacing(regions: list[dict[str, Any]], width: int, height: int) -> dict[str, Any]:
        """Report horizontal and vertical gaps between adjacent regions."""
        horizontal_gaps: list[int] = []
        vertical_gaps: list[int] = []
        for i in range(len(regions)):
            for j in range(i + 1, len(regions)):
                a = regions[i]["box"]
                b = regions[j]["box"]
                # Horizontal adjacency: a ends before b begins, similar vertical band.
                if a[2] <= b[0] and abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) < height * 0.4:
                    horizontal_gaps.append(b[0] - a[2])
                # Vertical adjacency: a ends above b begins, similar horizontal band.
                if a[3] <= b[1] and abs((a[0] + a[2]) / 2 - (b[0] + b[2]) / 2) < width * 0.4:
                    vertical_gaps.append(b[1] - a[3])

        def stats(values: list[int]) -> dict[str, Any]:
            if not values:
                return {"count": 0, "mean": None, "min": None, "max": None}
            return {
                "count": len(values),
                "mean": round(sum(values) / len(values), 2),
                "min": min(values),
                "max": max(values),
            }

        return {
            "horizontal_gaps_pixels": stats(horizontal_gaps),
            "vertical_gaps_pixels": stats(vertical_gaps),
        }
