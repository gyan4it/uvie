"""Layout analysis application service.

Delegates deterministic geometry/layout extraction to a LayoutAnalyzer
implementation. Results distinguish measured geometry from inferred semantics.
"""

from __future__ import annotations

from typing import Any

from uvie.domain.models import MediaAsset
from uvie.domain.ports import LayoutAnalyzer


class LayoutAnalysisService:
    """Run deterministic layout analysis on an image asset."""

    def __init__(self, layout_analyzer: LayoutAnalyzer) -> None:
        self._layout_analyzer = layout_analyzer

    def analyze_layout(self, asset: MediaAsset) -> dict[str, Any]:
        return self._layout_analyzer.analyze(asset)
