"""Determine which AFFINE matrix reproduces ``Image.rotate(phi)`` exactly.

PIL's ``transform(AFFINE)`` coefficients are an output->source map, which is
exactly the map needed to return OCR boxes to source coordinates. Verifying the
sign convention here avoids guessing.
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageChops

W, H = 61, 47


def probe() -> Image.Image:
    img = Image.new("L", (W, H), 255)
    px = img.load()
    for y in range(8, 14):
        for x in range(20, 41):
            px[x, y] = 0
    for y in range(30, 33):
        for x in range(10, 20):
            px[x, y] = 0
    return img


def matrix(phi_deg: float, sign: int) -> tuple[float, ...]:
    """sign=+1: (cos, sin, c, -sin, cos, f); sign=-1: (cos, -sin, c, sin, cos, f)."""
    phi = math.radians(phi_deg) * sign
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    cx, cy = W / 2.0, H / 2.0
    # Sampling map must be the inverse of the content rotation, so the
    # translation is expressed in the *rotated* frame.
    c = cx - (cos_p * cx - sin_p * cy)
    f = cy - (sin_p * cx + cos_p * cy)
    return (cos_p, -sin_p, c, sin_p, cos_p, f)


def main() -> None:
    img = probe()
    for phi in (3.5, -3.5, 30.0):
        try:
            reference = img.rotate(
                phi, resample=Image.Resampling.BICUBIC, fillcolor=255, center=(W / 2, H / 2)
            )
        except TypeError:  # PIL without center kwarg (older versions)
            reference = img.rotate(phi, resample=Image.Resampling.BICUBIC, fillcolor=255)
        for sign in (1, -1):
            candidate = img.transform(
                img.size,
                Image.Transform.AFFINE,
                matrix(phi, sign),
                resample=Image.Resampling.BICUBIC,
                fillcolor=255,
            )
            diff = np.abs(
                np.asarray(reference, dtype=np.int16) - np.asarray(candidate, dtype=np.int16)
            )
            print(
                f"phi={phi:>6} sign={sign:>2} max_diff={diff.max():>4} "
                f"mean_diff={diff.mean():.4f}"
            )
        _ = ImageChops


if __name__ == "__main__":
    main()
