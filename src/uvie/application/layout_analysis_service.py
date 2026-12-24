"""Layout analysis application service.

Delegates deterministic geometry/layout extraction to a LayoutAnalyzer
implementation. Results distinguish measured geometry from inferred semantics.

C1.4: attaches authoritative domain provenance (real engine identity, source
hash, measured duration, genuine parent lineage). No model identity is
invented for a deterministic analyzer.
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
from uvie.domain.ports import LayoutAnalyzer


class LayoutAnalysisService:
    """Run deterministic layout analysis on an image asset."""

    def __init__(self, layout_analyzer: LayoutAnalyzer) -> None:
        self._layout_analyzer = layout_analyzer

    def analyze_layout(
        self,
        asset: MediaAsset,
        *,
        parent_evidence_ids: Iterable[Any] | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        result = self._layout_analyzer.analyze(asset)
        duration_ms = (time.perf_counter() - started) * 1000

        source = None
        parents = list(parent_evidence_ids or ())
        if not parents:
            source = source_evidence(asset, method="layout_analysis")
            parents = [source]

        analyzer_name = type(self._layout_analyzer).__name__
        provenance = build_provenance(
            engine=str(result.get("engine") or analyzer_name),
            method="layout_analysis",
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
