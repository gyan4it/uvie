"""Evidence fusion across perception channels.

Combines CV measurements, OCR detections, and VLM inferences without
pretending they are equally reliable. Contradictions are surfaced, not
silently resolved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class FusedEvidence:
    measured: list[dict[str, Any]] = field(default_factory=list)
    ocr_detected: list[dict[str, Any]] = field(default_factory=list)
    model_inferred: list[dict[str, Any]] = field(default_factory=list)
    cross_validated: list[dict[str, Any]] = field(default_factory=list)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "measured": list(self.measured),
            "ocr_detected": list(self.ocr_detected),
            "model_inferred": list(self.model_inferred),
            "cross_validated": list(self.cross_validated),
            "conflicts": list(self.conflicts),
            "provenance": dict(self.provenance),
        }


class EvidenceFusion:
    """Fuse perception channel outputs with explicit conflict handling."""

    def fuse(
        self,
        *,
        cv_measurements: list[dict[str, Any]] | None = None,
        ocr_blocks: list[dict[str, Any]] | None = None,
        vlm_claims: list[dict[str, Any]] | None = None,
        vlm_summary: str | None = None,
    ) -> FusedEvidence:
        cv_items = list(cv_measurements or [])
        ocr_items = list(ocr_blocks or [])
        vlm_items = list(vlm_claims or [])

        measured = [{"source": "cv", "status": "measured", **item} for item in cv_items]
        ocr_detected = [{"source": "ocr", "status": "ocr_detected", **item} for item in ocr_items]
        model_inferred = [
            {"source": "vlm", "status": "model_inferred", **item} for item in vlm_items
        ]

        conflicts: list[dict[str, Any]] = []
        # Numeric conflict: if VLM summary states a count and OCR differs.
        if vlm_summary and ocr_items:
            import re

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

        # Cross-validation: a VLM claim supported by an OCR text match.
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
        }

        return FusedEvidence(
            measured=measured,
            ocr_detected=ocr_detected,
            model_inferred=model_inferred,
            cross_validated=cross_validated,
            conflicts=conflicts,
            provenance=provenance,
        )
