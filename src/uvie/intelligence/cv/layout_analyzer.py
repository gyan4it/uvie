"""Deterministic layout and spatial analysis.

Computes candidate regions, edges, alignment cues and spacing from decoded
pixels using OpenCV. Measured geometry is reported distinctly from any
inferred UI semantics; no semantic labels are invented from pixels alone.
"""

from __future__ import annotations

import os
from typing import Any

import cv2
import numpy as np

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

        # Foreground mask: adapt to light (document) vs dark backgrounds.
        if float(gray.mean()) > 127.0:
            _, foreground = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        else:
            _, foreground = cv2.threshold(gray, 1, 255, cv2.THRESH_BINARY)

        foreground_pixels = int(cv2.countNonZero(foreground))
        total_pixels = width * height

        # Content bounding box from foreground pixels.
        coords = cv2.findNonZero(foreground)
        if coords is not None and len(coords) > 0:
            x, y, w, h = cv2.boundingRect(coords)
            content_bbox = [int(x), int(y), int(x + w), int(y + h)]
            margins = {
                "left": int(x),
                "right": int(width - (x + w)),
                "top": int(y),
                "bottom": int(height - (y + h)),
            }
        else:
            content_bbox = None
            margins = {"left": width, "right": width, "top": height, "bottom": height}

        # Candidate regions from external contours of the foreground mask.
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
                    "semantics": "unlabeled",
                }
            )

        regions.sort(key=lambda r: (r["box"][1], r["box"][0]))

        alignment = self._compute_alignment(regions)
        spacing = self._compute_spacing(regions, width, height)

        # Connected components (excluding background).
        num_labels, _ = cv2.connectedComponents(foreground)
        connected_components = max(0, num_labels - 1)

        # Line detection via Hough transform on Canny edges.
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(
            edges,
            1,
            np.pi / 180,
            threshold=50,
            minLineLength=max(10, min(width, height) // 4),
            maxLineGap=10,
        )
        horizontal_lines = 0
        vertical_lines = 0
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                angle = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1)))
                length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
                if angle < 5 or angle > 175:
                    if length >= width * 0.25:
                        horizontal_lines += 1
                elif 85 <= angle <= 95:
                    if length >= height * 0.25:
                        vertical_lines += 1

        # Column candidates via vertical projection.
        column_projection = foreground.sum(axis=0)
        threshold = total_pixels * 0.001 if total_pixels else 0
        in_content = False
        column_candidates = 0
        for value in column_projection:
            if value > threshold and not in_content:
                column_candidates += 1
                in_content = True
            elif value <= threshold:
                in_content = False

        # Overlap area between region pairs.
        overlap_area = 0
        for i in range(len(regions)):
            for j in range(i + 1, len(regions)):
                a = regions[i]["box"]
                b = regions[j]["box"]
                ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
                iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
                overlap_area += ix * iy

        # Skew estimate via minAreaRect of foreground points.
        skew_angle = 0.0
        if coords is not None and len(coords) > 10:
            rect = cv2.minAreaRect(coords)
            angle = rect[2]
            if angle < -45:
                angle += 90
            skew_angle = round(float(angle), 2)

        table_grid_candidate = horizontal_lines >= 2 and vertical_lines >= 2

        graphic_region_count = sum(1 for r in regions if r["area"] >= (width * height) // 100)

        return {
            "coordinate_space": "pixel",
            "source_dimensions": source_dimensions,
            "content_bbox": content_bbox,
            "margins_px": margins,
            "blank_area_ratio": round(1.0 - (foreground_pixels / total_pixels), 4)
            if total_pixels
            else 1.0,
            "region_count": len(regions),
            "regions": regions,
            "alignment": alignment,
            "spacing": spacing,
            "connected_components": connected_components,
            "horizontal_line_count": horizontal_lines,
            "vertical_line_count": vertical_lines,
            "column_candidates": column_candidates,
            "overlap_area_px": int(overlap_area),
            "skew_angle_degrees": skew_angle,
            "table_grid_candidate": table_grid_candidate,
            "graphic_region_count": graphic_region_count,
            "method": "opencv_contours",
            "note": "Boxes are measured geometry; semantics are unlabeled.",
        }

    @staticmethod
    def _compute_alignment(regions: list[dict[str, Any]]) -> dict[str, Any]:
        tolerance = 4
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
        horizontal_gaps: list[int] = []
        vertical_gaps: list[int] = []
        for i in range(len(regions)):
            for j in range(i + 1, len(regions)):
                a = regions[i]["box"]
                b = regions[j]["box"]
                if a[2] <= b[0] and abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) < height * 0.4:
                    horizontal_gaps.append(b[0] - a[2])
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
