"""Colour analysis application service.

Delegates deterministic palette extraction to a ColorAnalyzer implementation.
No VLM is involved; values are derived from decoded pixels.

C1.4: attaches authoritative domain provenance (real analyzer identity,
source hash, measured duration, genuine parent lineage). Palette size is
recorded as the actual extraction method parameter, not as a model id.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from typing import Any

from uvie.application.provenance_capture import (
    asset_source_hash,
    build_provenance,
    evidence_to_dict,
    merge_provenance_dict,
    source_evidence,
)
from uvie.domain.models import MediaAsset
from uvie.domain.ports import ColorAnalyzer


class ColorAnalysisService:
    """Run deterministic colour palette extraction on an image asset."""

    def __init__(self, color_analyzer: ColorAnalyzer) -> None:
        self._color_analyzer = color_analyzer

    def analyze_colors(
        self,
        asset: MediaAsset,
        palette_size: int = 8,
        *,
        parent_evidence_ids: Iterable[Any] | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        result = self._color_analyzer.analyze(asset, palette_size)
        duration_ms = (time.perf_counter() - started) * 1000

        source = None
        parents = list(parent_evidence_ids or ())
        if not parents:
            source = source_evidence(asset, method="color_palette_extraction")
            parents = [source]

        analyzer_name = type(self._color_analyzer).__name__
        provenance = build_provenance(
            engine=str(result.get("engine") or analyzer_name),
            method=f"color_palette_extraction(palette_size={palette_size})",
            adapter=analyzer_name,
            coordinate_space=str(result.get("coordinate_space") or "pixel"),
            source_hash=asset_source_hash(asset),
            duration_ms=duration_ms,
            preprocessing=list(result.get("preprocessing") or []),
            parent_evidence_ids=parents,
            transformation_history=list(result.get("transformation_history") or []),
        )
        output = merge_provenance_dict(result, provenance)
        if source is not None:
            output["source_evidence"] = evidence_to_dict(source)
        return output
