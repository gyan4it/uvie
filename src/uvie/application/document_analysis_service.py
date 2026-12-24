"""Document analysis application service.

Delegates OCR / document text extraction to a replaceable OCRAdapter.
Returns text spans, region boxes and reading order without silently
correcting uncertain text.

C1.4: the OCR adapter's own provenance keys stay authoritative and are
extended with the authoritative domain ``Provenance`` fields (identity,
timing, lineage, transformations). Only values the runtime actually
produced are recorded; ``model_id``/``model_digest`` stay ``None`` because
deterministic OCR has no model identity.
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
from uvie.domain.ports import OCRAdapter


class DocumentAnalysisService:
    """Run OCR / document extraction on an image or document asset."""

    def __init__(self, ocr_adapter: OCRAdapter) -> None:
        self._ocr_adapter = ocr_adapter

    def read_document(
        self,
        asset: MediaAsset,
        *,
        parent_evidence_ids: Iterable[Any] | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        result = self._ocr_adapter.extract(asset)
        duration_ms = (time.perf_counter() - started) * 1000

        # Real lineage: either caller-supplied parent evidence, or a genuine
        # source-evidence record for the submitted asset (emitted below).
        source = None
        parents = list(parent_evidence_ids or ())
        if not parents:
            source = source_evidence(asset, method="ocr_extract")
            parents = [source]

        preprocessing = list(result.get("preprocessing", []))
        provenance = build_provenance(
            engine=str(result.get("engine") or "unknown"),
            method="ocr_extract",
            adapter=type(self._ocr_adapter).__name__,
            coordinate_space=str(result.get("coordinate_space") or "pixel"),
            source_hash=asset_source_hash(asset),
            duration_ms=duration_ms,
            preprocessing=preprocessing,
            parent_evidence_ids=parents,
            transformation_history=(
                ["ocr_boxes_mapped_to_source_coordinates"]
                if result.get("coordinate_transform") is not None
                else []
            ),
        )
        output = merge_provenance_dict(
            {
                "engine": result.get("engine"),
                "engine_version": result.get("engine_version"),
                "language": result.get("language"),
                "preprocessing": preprocessing,
                "preprocessing_decision": result.get("preprocessing_decision"),
                "coordinate_transform": result.get("coordinate_transform"),
                "comparison": result.get("comparison"),
                "coordinate_space": result.get("coordinate_space", "pixel"),
                "text": result.get("text", ""),
                "spans": list(result.get("spans", [])),
                "lines": list(result.get("lines", [])),
                "reading_order": list(result.get("reading_order", [])),
                "uncertain": list(result.get("uncertain", [])),
                "provenance": result.get("provenance", {}),
            },
            provenance,
        )
        if source is not None:
            output["source_evidence"] = evidence_to_dict(source)
        return output
