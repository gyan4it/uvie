"""Colour analysis application service.

Delegates deterministic palette extraction to a ColorAnalyzer implementation.
No VLM is involved; values are derived from decoded pixels.
"""

from __future__ import annotations

from typing import Any

from uvie.domain.models import MediaAsset
from uvie.domain.ports import ColorAnalyzer


class ColorAnalysisService:
    """Run deterministic colour palette extraction on an image asset."""

    def __init__(self, color_analyzer: ColorAnalyzer) -> None:
        self._color_analyzer = color_analyzer

    def analyze_colors(self, asset: MediaAsset, palette_size: int = 8) -> dict[str, Any]:
        return self._color_analyzer.analyze(asset, palette_size)
