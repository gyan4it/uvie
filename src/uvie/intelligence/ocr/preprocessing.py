"""Quality-driven OCR preprocessing.

Phase 16.3 Workstream B. Preprocessing is *decided* from measurement, never
applied blindly, and always reversible in coordinate terms:

* the original file is never modified;
* every applied operation is recorded, together with the measurement that
  triggered it;
* the exact output->source affine map is recorded, so OCR boxes are reported in
  original-image coordinates;
* an already-readable image receives no operations at all;
* on any failure the caller keeps a safe fallback to the untouched source.

Which operations exist here is not a design opinion. Each candidate was measured
against the real Tesseract engine on pages rasterized from a real SET-3 paper and
then degraded in memory (``work/bench_16_3/probe_ops.py``, raw results in
``work/bench_16_3/op_probe.json``). Two operations improved measured mean
confidence consistently; four did not and are deliberately absent:

===========================  ==========================  =====================
operation                    measured effect             decision
===========================  ==========================  =====================
deskew (corrected sign)      +1.10 / +2.72 confidence     implemented, gated
unsharp-mask sharpen         +2.31 / +1.38 confidence     implemented, gated
grayscale                    +-0.00 (no change)           rejected: no gain
autocontrast                 +0.19 / +0.44, and -0.76     rejected: not reliable
Otsu binarize                -0.64 / -0.93 confidence     rejected: harmful
median denoise               -1.13 / -1.45 confidence     rejected: harmful
2x upscale                   -0.90 confidence             rejected: harmful
===========================  ==========================  =====================

Two of the analyzer's own metrics also failed to discriminate and are therefore
not used as triggers (recorded in ``rejected_signals`` so the decision stays
auditable): ``skew_angle_degrees`` reports 0.00 on a page rotated by 3.5 degrees,
and ``noise_estimate`` is *lower* on a deliberately noisy page than on a clean
one. Skew is measured here with a projection-profile estimator instead.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageFilter, ImageOps

# Measured separation on the derived page set (see module docstring):
#   blur (2 variants)          23.2 - 31.6
#   low contrast (next lowest) 135.9 - 174.6
# 120 sits between the blurred pages and every readable page.
SHARPEN_BLUR_THRESHOLD = 120.0
# Projection-profile estimates are +-0.25 degrees on straight pages and 3.5 on
# a page rotated by 3.5 degrees; 1.0 separates them with margin.
DESKEW_THRESHOLD_DEGREES = 1.0
MAX_DESKEW_DEGREES = 10.0
SKEW_COARSE_STEP = 1.0
SKEW_FINE_STEP = 0.1
SKEW_SEARCH_LIMIT = 6.0
SKEW_WORK_WIDTH = 600

UNSHARP: dict[str, Any] = {"radius": 1.5, "percent": 150, "threshold": 3}

_IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)


@dataclass(frozen=True)
class PreprocessDecision:
    """What measurement implies, decided before any pixel is touched."""

    operations: tuple[str, ...] = ()
    reasons: dict[str, str] = field(default_factory=dict)
    skipped: tuple[dict[str, Any], ...] = ()
    rejected_signals: tuple[dict[str, Any], ...] = ()
    quality: dict[str, Any] = field(default_factory=dict)

    @property
    def needed(self) -> bool:
        return bool(self.operations)

    def to_dict(self) -> dict[str, Any]:
        return {
            "needed": self.needed,
            "operations": list(self.operations),
            "reasons": dict(self.reasons),
            "skipped": [dict(item) for item in self.skipped],
            "rejected_signals": [dict(item) for item in self.rejected_signals],
            "quality": dict(self.quality),
        }


def _otsu_threshold(values: np.ndarray) -> int:
    histogram = np.bincount(values.ravel(), minlength=256).astype(np.float64)
    total = float(histogram.sum())
    if total <= 0:
        return 128
    levels = np.arange(256, dtype=np.float64)
    cumulative_weight = np.cumsum(histogram)
    cumulative_sum = np.cumsum(levels * histogram)
    weight_background = cumulative_weight[:-1]
    weight_foreground = total - weight_background
    valid = (weight_background > 0) & (weight_foreground > 0)
    if not bool(valid.any()):
        return 128
    sum_background = cumulative_sum[:-1]
    mean_background = np.divide(
        sum_background, weight_background, out=np.zeros_like(sum_background), where=valid
    )
    mean_foreground = np.divide(
        cumulative_sum[-1] - sum_background,
        weight_foreground,
        out=np.zeros_like(sum_background),
        where=valid,
    )
    between = weight_background * weight_foreground * (mean_background - mean_foreground) ** 2
    between = np.where(valid, between, -1.0)
    return int(np.argmax(between))


def _projection_score(mask: Image.Image, angle: float) -> float:
    rotated = mask.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=0, expand=False)
    rows = np.asarray(rotated, dtype=np.float32).sum(axis=1)
    if rows.size == 0:
        return 0.0
    centred = rows - rows.mean()
    return float(np.dot(centred, centred))


def estimate_skew(storage_ref: str) -> float:
    """Estimate page skew with a projection-profile search, in degrees.

    Returns the rotation that best aligns the ink rows, i.e. the angle to apply
    to rectify the page. Returns ``0.0`` when the estimate is not trustworthy
    (undecodable image, too little ink, or no clear maximum).
    """
    try:
        with Image.open(storage_ref) as opened:
            gray = ImageOps.grayscale(opened)
    except Exception:  # noqa: BLE001 - estimation is advisory
        return 0.0

    if gray.width <= 0 or gray.height <= 0:
        return 0.0
    if gray.width > SKEW_WORK_WIDTH:
        scale = SKEW_WORK_WIDTH / gray.width
        gray = gray.resize(
            (SKEW_WORK_WIDTH, max(1, int(gray.height * scale))), Image.Resampling.BILINEAR
        )

    values = np.asarray(gray)
    if values.size == 0:
        return 0.0
    ink_fraction = float((values < 200).mean())
    # A near-blank page has no ink rows to align.
    if ink_fraction < 0.002:
        return 0.0

    threshold = _otsu_threshold(values)
    ink = values <= threshold
    mask = Image.fromarray(np.where(ink, 255, 0).astype(np.uint8), mode="L")

    best_angle = 0.0
    best_score = -1.0
    coarse = np.arange(
        -SKEW_SEARCH_LIMIT, SKEW_SEARCH_LIMIT + SKEW_COARSE_STEP / 2, SKEW_COARSE_STEP
    )
    for angle in coarse:
        score = _projection_score(mask, float(angle))
        if score > best_score:
            best_score, best_angle = score, float(angle)

    fine = np.arange(
        best_angle - SKEW_COARSE_STEP, best_angle + SKEW_COARSE_STEP + 1e-9, SKEW_FINE_STEP
    )
    for angle in fine:
        score = _projection_score(mask, float(angle))
        if score > best_score:
            best_score, best_angle = score, float(angle)

    return round(best_angle, 2)


def decide(quality: dict[str, Any], measured_skew: float | None = None) -> PreprocessDecision:
    """Derive a preprocessing plan from measured quality and measured skew."""
    operations: list[str] = []
    reasons: dict[str, str] = {}
    skipped: list[dict[str, Any]] = []

    dimensions = quality.get("dimensions") or {}
    width = int(dimensions.get("width") or 0)
    height = int(dimensions.get("height") or 0)
    blur = quality.get("blur_laplacian_variance")
    brightness = quality.get("brightness_mean")

    skew = float(measured_skew or 0.0)
    magnitude = abs(skew)
    if magnitude > DESKEW_THRESHOLD_DEGREES:
        if magnitude <= MAX_DESKEW_DEGREES:
            operations.append("deskew")
            reasons["deskew"] = (
                f"projection-profile skew {skew:+.2f} deg exceeds {DESKEW_THRESHOLD_DEGREES:g} deg"
            )
        else:
            skipped.append(
                {
                    "operation": "deskew",
                    "reason": (
                        f"measured skew {skew:+.2f} deg exceeds the safe limit of "
                        f"{MAX_DESKEW_DEGREES:g} deg; estimate treated as unreliable"
                    ),
                }
            )
    else:
        skipped.append(
            {
                "operation": "deskew",
                "reason": (
                    f"measured skew {skew:+.2f} deg is within "
                    f"{DESKEW_THRESHOLD_DEGREES:g} deg; rotation cannot help"
                ),
            }
        )

    if isinstance(blur, (int, float)) and blur < SHARPEN_BLUR_THRESHOLD:
        operations.append("sharpen")
        reasons["sharpen"] = (
            f"measured blur {blur:.1f} < {SHARPEN_BLUR_THRESHOLD:g}; "
            "unsharp mask measured +1.38 to +2.31 mean confidence"
        )
    else:
        skipped.append(
            {
                "operation": "sharpen",
                "reason": (
                    f"measured blur {blur} is at or above {SHARPEN_BLUR_THRESHOLD:g}; "
                    "sharpening a readable page measured slightly negative"
                ),
            }
        )

    order = ("deskew", "sharpen")
    operations = sorted(set(operations), key=order.index)

    if not operations:
        reasons["none"] = "measured quality is readable; original image used unchanged"

    rejected_signals = (
        {
            "signal": "skew_angle_degrees",
            "reason": "reports 0.00 deg on a page rotated by 3.5 deg; not discriminative",
            "replaced_by": "projection-profile estimator (estimate_skew)",
        },
        {
            "signal": "noise_estimate",
            "reason": "lower on a deliberately noisy page (42.5) than on a clean one (73.3)",
            "replaced_by": None,
        },
        {
            "signal": "autocontrast",
            "reason": "measured +0.19/+0.44 and -0.76 confidence; not reliable",
            "replaced_by": None,
        },
        {
            "signal": "otsu_binarize",
            "reason": "measured -0.64/-0.93 confidence; harmful",
            "replaced_by": None,
        },
        {
            "signal": "median_denoise",
            "reason": "measured -1.13/-1.45 confidence; harmful",
            "replaced_by": None,
        },
        {
            "signal": "upscale",
            "reason": "measured -0.90 confidence; harmful",
            "replaced_by": None,
        },
    )

    return PreprocessDecision(
        operations=tuple(operations),
        reasons=reasons,
        skipped=tuple(skipped),
        rejected_signals=rejected_signals,
        quality={
            "width": width,
            "height": height,
            "blur_laplacian_variance": blur,
            "brightness_mean": brightness,
            "contrast_std": quality.get("contrast_std"),
            "skew_angle_degrees_reported": quality.get("skew_angle_degrees"),
            "skew_angle_degrees_measured": skew,
            "noise_estimate": quality.get("noise_estimate"),
            "text_readability_proxy": quality.get("text_readability_proxy"),
        },
    )


def rotation_matrix(angle_degrees: float, width: int, height: int) -> tuple[float, ...]:
    """Output->source AFFINE coefficients for a rotation about the centre.

    Verified byte-identical to ``PIL.Image.rotate(angle_degrees)`` in
    ``work/bench_16_3/verify_affine.py`` (max pixel difference 0).
    """
    phi = math.radians(angle_degrees)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    cx, cy = width / 2.0, height / 2.0
    c = cx - (cos_p * cx - sin_p * cy)
    f = cy - (sin_p * cx + cos_p * cy)
    return (cos_p, -sin_p, c, sin_p, cos_p, f)


def apply_decision(storage_ref: str, decision: PreprocessDecision) -> tuple[Any, dict[str, Any]]:
    """Apply a decision to an in-memory copy, returning the image and a record.

    Never raises. On failure the original path is returned with
    ``fallback: True`` so OCR can still run on the untouched source.
    """
    record: dict[str, Any] = {
        "applied": [],
        "operations": [],
        "source_dimensions": None,
        "output_dimensions": None,
        "coordinate_transform": None,
        "fallback": False,
        "fallback_reason": None,
    }
    if not decision.operations:
        record["coordinate_transform"] = identity_transform()
        return storage_ref, record

    try:
        with Image.open(storage_ref) as opened:
            image: Image.Image = opened.convert("RGB")
        source_width, source_height = image.size
        record["source_dimensions"] = {"width": source_width, "height": source_height}

        affine: tuple[float, ...] = _IDENTITY
        rotation_degrees = 0.0

        for operation in decision.operations:
            if operation == "deskew":
                rotation_degrees = float(
                    (decision.quality or {}).get("skew_angle_degrees_measured") or 0.0
                )
                affine = rotation_matrix(rotation_degrees, source_width, source_height)
                image = image.transform(
                    image.size,
                    Image.Transform.AFFINE,
                    affine,
                    resample=Image.Resampling.BICUBIC,
                    fillcolor=(255, 255, 255),
                )
                record["operations"].append(
                    {"name": "deskew", "angle_degrees": round(rotation_degrees, 3)}
                )
            elif operation == "sharpen":
                image = image.filter(ImageFilter.UnsharpMask(**UNSHARP))
                record["operations"].append(
                    {"name": "sharpen", "filter": "unsharp_mask", **UNSHARP}
                )
            else:  # pragma: no cover - guarded by decide()
                raise ValueError(f"unsupported operation: {operation}")

        record["applied"] = [op["name"] for op in record["operations"]]
        record["output_dimensions"] = {"width": image.size[0], "height": image.size[1]}
        record["coordinate_transform"] = {
            "type": "affine_output_to_source",
            "scale": 1.0,
            "affine_output_to_source": list(affine),
            "rotation_degrees": round(rotation_degrees, 3),
            "exact": True,
            "note": "geometry unchanged except rotation; sharpen does not move pixels",
        }
        return image, record
    except Exception as exc:  # noqa: BLE001 - preprocessing must never block OCR
        record["fallback"] = True
        record["fallback_reason"] = str(exc)
        record["applied"] = []
        record["coordinate_transform"] = identity_transform()
        return storage_ref, record


def identity_transform() -> dict[str, Any]:
    return {
        "type": "affine_output_to_source",
        "scale": 1.0,
        "affine_output_to_source": list(_IDENTITY),
        "rotation_degrees": 0.0,
        "exact": True,
    }


def map_box_to_source(box: list[int], transform: dict[str, Any] | None) -> list[int]:
    """Map a box from transformed-image pixels back to source-image pixels."""
    if not transform:
        return [int(v) for v in box]
    scale = float(transform.get("scale") or 1.0) or 1.0
    affine = transform.get("affine_output_to_source") or list(_IDENTITY)
    a, b, c, d, e, f = (float(v) for v in affine[:6])

    x0, y0, x1, y1 = (float(v) / scale for v in box[:4])

    def forward(x: float, y: float) -> tuple[float, float]:
        return (a * x + b * y + c, d * x + e * y + f)

    sx0, sy0 = forward(x0, y0)
    sx1, sy1 = forward(x1, y1)
    return [
        int(round(min(sx0, sx1))),
        int(round(min(sy0, sy1))),
        int(round(max(sx0, sx1))),
        int(round(max(sy0, sy1))),
    ]
