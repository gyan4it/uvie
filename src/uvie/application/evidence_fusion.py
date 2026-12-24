"""Evidence fusion across perception channels.

Combines CV measurements, OCR detections, and VLM inferences without
pretending they are equally reliable. Contradictions are surfaced, not
silently resolved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from uvie.application.conflict_detection import (
    detect_semantic_conflicts,
    detect_spatial_conflicts,
    detect_temporal_conflicts,
)


@dataclass(frozen=True)
class FusedEvidence:
    measured: list[dict[str, Any]] = field(default_factory=list)
    ocr_detected: list[dict[str, Any]] = field(default_factory=list)
    model_inferred: list[dict[str, Any]] = field(default_factory=list)
    cross_validated: list[dict[str, Any]] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    indeterminate: list[dict[str, Any]] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "measured": list(self.measured),
            "ocr_detected": list(self.ocr_detected),
            "model_inferred": list(self.model_inferred),
            "cross_validated": list(self.cross_validated),
            "conflicts": list(self.conflicts),
            "indeterminate": list(self.indeterminate),
            "provenance": dict(self.provenance),
        }

    def to_legacy_dict(self) -> dict[str, Any]:
        return self.to_dict()

    def to_typed(self) -> FusedEvidence:
        return self

    @classmethod
    def from_legacy_dict(cls, payload: dict[str, Any]) -> FusedEvidence:
        return cls(
            measured=list(payload.get("measured", [])),
            ocr_detected=list(payload.get("ocr_detected", [])),
            model_inferred=list(payload.get("model_inferred", [])),
            cross_validated=list(payload.get("cross_validated", [])),
            conflicts=list(payload.get("conflicts", [])),
            indeterminate=list(payload.get("indeterminate", [])),
            provenance=dict(payload.get("provenance", {})),
        )


def _to_dict(item: Any) -> dict[str, Any]:
    """Convert a typed evidence item or dict to a dict."""
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "__dataclass_fields__"):
        result = {}
        for k in item.__dataclass_fields__:
            v = getattr(item, k)
            if hasattr(v, "value"):
                v = v.value
            result[k] = v
        return result
    return {"value": item}


class EvidenceFusion:
    """Fuse perception channel outputs with explicit conflict handling."""

    def fuse(
        self,
        *,
        cv_measurements: list[Any] | None = None,
        ocr_blocks: list[Any] | None = None,
        vlm_claims: list[Any] | None = None,
        vlm_summary: str | None = None,
        video_frames: list[Any] | None = None,
        semantic_items: list[Any] | None = None,
        temporal_items: list[Any] | None = None,
        max_comparisons: int = 10_000,
    ) -> FusedEvidence:
        """Fuse perception-channel outputs and return a typed, backward-compatible result."""
        cv_items = [_to_dict(x) for x in (cv_measurements or [])]
        ocr_items = [_to_dict(x) for x in (ocr_blocks or [])]
        vlm_items = [_to_dict(x) for x in (vlm_claims or [])]

        measured = [{"source": "cv", "status": "measured", **item} for item in cv_items]
        ocr_detected = [{"source": "ocr", "status": "ocr_detected", **item} for item in ocr_items]
        model_inferred = [
            {"source": "vlm", "status": "model_inferred", **item} for item in vlm_items
        ]

        conflicts: list[dict[str, Any]] = []
        indeterminate: list[dict[str, Any]] = []

        # 1. Numeric conflict: VLM summary states a count and OCR differs.
        if vlm_summary and ocr_items:
            numbers = [int(n) for n in re.findall(r"\b(\d+)\b", vlm_summary)]
            for n in numbers:
                if n != len(ocr_items):
                    conflicts.append(
                        {
                            "type": "count_mismatch",
                            "vlm_stated": n,
                            "ocr_count": len(ocr_items),
                            "status": "contradicted",
                            "resolution": "none; both values preserved",
                        }
                    )
                    break

        # 2. Spatial conflict, with explicit coordinate-space compatibility.
        spatial_conflicts, spatial_indeterminate = detect_spatial_conflicts(
            cv_items, vlm_items, max_comparisons=max_comparisons
        )
        conflicts.extend(spatial_conflicts)
        indeterminate.extend(spatial_indeterminate)

        # 3. Semantic conflict: comparable entity/property values disagree.
        semantic_candidates = semantic_items
        if semantic_candidates is None:
            semantic_candidates = [*cv_items, *ocr_items, *vlm_items]
        semantic_conflicts, semantic_indeterminate = detect_semantic_conflicts(
            semantic_candidates, max_comparisons=max_comparisons
        )
        conflicts.extend(semantic_conflicts)
        indeterminate.extend(semantic_indeterminate)

        # 4. Temporal conflict: same entity at the same event time, invalid
        # intervals, negative durations, and inconsistent video frame timestamps.
        temporal_candidates = temporal_items
        if temporal_candidates is None:
            temporal_candidates = [*cv_items, *ocr_items, *vlm_items]
        temporal_conflicts, temporal_indeterminate = detect_temporal_conflicts(
            temporal_candidates, video_frames=video_frames, max_comparisons=max_comparisons
        )
        conflicts.extend(temporal_conflicts)
        indeterminate.extend(temporal_indeterminate)

        # Cross-validation: VLM claim supported by OCR text match.
        cross_validated: list[dict[str, Any]] = []
        for claim in vlm_items:
            statement = str(claim.get("statement", ""))
            if statement and any(
                statement.lower() in str(b.get("text", "")).lower() for b in ocr_items
            ):
                cross_validated.append({"claim": claim, "support": "ocr"})

        provenance = {
            "cv_count": len(cv_items),
            "ocr_count": len(ocr_items),
            "vlm_count": len(vlm_items),
            "conflict_count": len(conflicts),
            "indeterminate_count": len(indeterminate),
            "cross_validated_count": len(cross_validated),
        }

        return FusedEvidence(
            measured=measured,
            ocr_detected=ocr_detected,
            model_inferred=model_inferred,
            cross_validated=cross_validated,
            conflicts=conflicts,
            indeterminate=indeterminate,
            provenance=provenance,
        )

    def fuse_typed(self, **kwargs: Any) -> FusedEvidence:
        """Explicit typed entry point (additive alias for ``fuse``)."""
        return self.fuse(**kwargs)


def _bboxes_overlap(a: Any, b: Any) -> bool:
    """Check if two bounding boxes overlap."""
    try:
        if isinstance(a, (list, tuple)) and len(a) == 4:
            ax1, ay1, ax2, ay2 = float(a[0]), float(a[1]), float(a[2]), float(a[3])
        elif isinstance(a, dict):
            ax1 = float(a.get("x_min", a.get("x1", 0)) or 0)
            ay1 = float(a.get("y_min", a.get("y1", 0)) or 0)
            ax2 = float(a.get("x_max", a.get("x2", 0)) or 0)
            ay2 = float(a.get("y_max", a.get("y2", 0)) or 0)
        else:
            return False
        if isinstance(b, (list, tuple)) and len(b) == 4:
            bx1, by1, bx2, by2 = float(b[0]), float(b[1]), float(b[2]), float(b[3])
        elif isinstance(b, dict):
            bx1 = float(b.get("x_min", b.get("x1", 0)) or 0)
            by1 = float(b.get("y_min", b.get("y1", 0)) or 0)
            bx2 = float(b.get("x_max", b.get("x2", 0)) or 0)
            by2 = float(b.get("y_max", b.get("y2", 0)) or 0)
        else:
            return False
        return not (ax2 <= bx1 or bx2 <= ax1 or ay2 <= by1 or by2 <= ay1)
    except (TypeError, ValueError):
        return False
