"""Phase 16.3 Workstream B measurement: quality metrics + OCR before/after.

Runs the real ``ImageQualityAnalyzer``, the real preprocessing decision, and
the real Tesseract engine with ``preprocess="none"`` vs ``preprocess="adaptive"``
on the derived pages produced by ``prepare_ocr_assets.py``.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from uvie.domain.models import MediaAsset
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.ocr.preprocessing import decide
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "ocr_assets"


def _asset(path: Path) -> MediaAsset:
    return MediaAsset(source_name=path.name, mime_type="image/png", storage_ref=str(path))


def _stats(result: dict[str, Any]) -> dict[str, Any]:
    spans = result.get("spans") or []
    confidences = [s["confidence"] for s in spans if s.get("confidence") is not None]
    return {
        "span_count": len(spans),
        "text_chars": len((result.get("text") or "").strip()),
        "mean_confidence": (
            round(sum(confidences) / len(confidences), 2) if confidences else None
        ),
        "uncertain_count": len(result.get("uncertain") or []),
        "preprocessing": result.get("preprocessing"),
        "applied": (result.get("preprocessing_decision") or {}).get("applied"),
        "fallback": (result.get("preprocessing_decision") or {}).get("fallback"),
    }


def main() -> None:
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    baseline = TesseractOCRAdapter(preprocess="none")
    adaptive = TesseractOCRAdapter(preprocess="adaptive", compare_preprocessing=True)
    analyzer = ImageQualityAnalyzer()

    rows: list[dict[str, Any]] = []
    for entry in manifest:
        path = ASSETS / entry["file"]
        quality = analyzer.analyze(_asset(path))
        decision = decide(quality)

        t0 = time.perf_counter()
        before = baseline.extract(_asset(path))
        before_ms = round((time.perf_counter() - t0) * 1000, 1)

        t0 = time.perf_counter()
        after = adaptive.extract(_asset(path))
        after_ms = round((time.perf_counter() - t0) * 1000, 1)

        rows.append(
            {
                "file": entry["file"],
                "variant": entry["variant"],
                "quality": {
                    "blur_laplacian_variance": quality["blur_laplacian_variance"],
                    "brightness_mean": quality["brightness_mean"],
                    "contrast_std": quality["contrast_std"],
                    "skew_angle_degrees": quality["skew_angle_degrees"],
                    "noise_estimate": quality["noise_estimate"],
                    "text_readability_proxy": quality["text_readability_proxy"],
                },
                "decision": decision.to_dict(),
                "before": {**_stats(before), "duration_ms": before_ms},
                "after": {**_stats(after), "duration_ms": after_ms},
            }
        )

    out = HERE / "ocr_results.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    header = (
        f"{'variant':<12}{'ops':<40}{'spans b/a':<12}{'chars b/a':<12}"
        f"{'conf b/a':<16}{'verdict'}"
    )
    print(header)
    ops_by_variant: dict[str, set[tuple[str, ...]]] = {}
    for row in rows:
        ops = ",".join(row["decision"]["operations"]) or "none"
        ops_by_variant.setdefault(row["variant"], set()).add(
            tuple(row["decision"]["operations"])
        )
        print(
            f"{row['variant']:<12}{ops:<40}"
            f"{str(row['before']['span_count']) + '/' + str(row['after']['span_count']):<12}"
            f"{str(row['before']['text_chars']) + '/' + str(row['after']['text_chars']):<12}"
            f"{str(row['before']['mean_confidence']) + '/' + str(row['after']['mean_confidence']):<16}"
            f"{(row['after'].get('preprocessing') or [])}"
        )
    print("\ndecision stability across pages:")
    for variant, sets in ops_by_variant.items():
        print(f"  {variant}: {sorted(sets)}")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
