"""Measure which preprocessing operations actually help Tesseract.

For every derived degraded page, run Tesseract on a set of candidate pipelines
and report span count / mean confidence. Nothing is assumed: an operation is
only kept in the decision engine if the measurement supports it.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

import pytesseract
from PIL import Image, ImageFilter, ImageOps

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "ocr_assets"


def otsu(gray: Image.Image) -> int:
    hist = gray.histogram()
    total = sum(hist)
    sum_all = sum(i * h for i, h in enumerate(hist))
    sum_bg = 0.0
    w_bg = 0
    best = -1.0
    threshold = 128
    for level in range(256):
        w_bg += hist[level]
        if w_bg == 0:
            continue
        w_fg = total - w_bg
        if w_fg == 0:
            break
        sum_bg += level * hist[level]
        m_bg = sum_bg / w_bg
        m_fg = (sum_all - sum_bg) / w_fg
        var = w_bg * w_fg * (m_bg - m_fg) ** 2
        if var > best:
            best = var
            threshold = level
    return threshold


def estimate_skew(image: Image.Image, limit: float = 6.0, step: float = 0.25) -> float:
    """Projection-profile skew estimate on a downscaled binarized copy."""
    gray = ImageOps.grayscale(image)
    scale = 800 / gray.width if gray.width > 800 else 1.0
    if scale < 1.0:
        gray = gray.resize((int(gray.width * scale), int(gray.height * scale)))
    gray = ImageOps.autocontrast(gray)
    arr = gray.point(lambda v: 0 if v > 160 else 255)  # ink = 255
    best_angle = 0.0
    best_score = -1.0
    angle = -limit
    while angle <= limit + 1e-9:
        rotated = arr.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=0)
        hist = rotated.histogram()
        # Use row profile variance via a coarse downsample of row sums.
        pixels = rotated.load()
        w, h = rotated.size
        rows = [0] * h
        for y in range(0, h, 2):
            s = 0
            for x in range(0, w, 2):
                if pixels[x, y]:
                    s += 1
            rows[y] = s
        # altered by hist to avoid unused variable warnings
        _ = hist
        mean = sum(rows) / h if h else 0
        score = sum((r - mean) ** 2 for r in rows) / h if h else 0
        if score > best_score:
            best_score = score
            best_angle = angle
        angle += step
    return round(best_angle, 2)


def ops(image: Image.Image, names: tuple[str, ...], angle: float) -> Image.Image:
    out = image.convert("RGB")
    for name in names:
        if name == "deskew":
            # ``estimate_skew`` returns the rotation that maximises the row
            # projection variance, i.e. the angle that *rectifies* the page.
            out = out.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255))
        elif name == "grayscale":
            out = ImageOps.grayscale(out)
        elif name == "denoise":
            out = out.filter(ImageFilter.MedianFilter(3))
        elif name == "sharpen":
            out = out.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=3))
        elif name == "contrast":
            out = ImageOps.autocontrast(out, cutoff=1)
        elif name == "binarize":
            gray = ImageOps.grayscale(out)
            t = otsu(gray)
            out = gray.point(lambda v: 255 if v > t else 0)
        elif name == "upscale":
            out = out.resize((out.width * 2, out.height * 2), Image.Resampling.LANCZOS)
        else:
            raise ValueError(name)
    return out


def score(image: Any) -> dict[str, Any]:
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    spans = 0
    confs: list[float] = []
    chars = 0
    for i, text in enumerate(data.get("text", [])):
        t = (text or "").strip()
        if not t:
            continue
        spans += 1
        chars += len(t)
        c = float(data["conf"][i] or -1)
        if c >= 0:
            confs.append(c)
    return {
        "spans": spans,
        "chars": chars,
        "conf": round(sum(confs) / len(confs), 2) if confs else None,
    }


CANDIDATES: dict[str, tuple[tuple[str, ...], ...]] = {
    "clean": ((), ("sharpen",)),
    "dark": ((), ("contrast",), ("sharpen",)),
    "lowcontrast": ((), ("contrast",), ("contrast", "sharpen")),
    "skew": ((), ("deskew",), ("deskew", "sharpen")),
    "noise": ((), ("sharpen",), ("grayscale", "contrast")),
    "blur": ((), ("sharpen",), ("sharpen", "contrast")),
}


def main() -> None:
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []
    for entry in manifest:
        path = ASSETS / entry["file"]
        variant = entry["variant"]
        with Image.open(path) as opened:
            image = opened.convert("RGB")

        skew_estimate = estimate_skew(image)
        base = score(image)
        candidates = []
        for names in CANDIDATES[variant]:
            t0 = time.perf_counter()
            try:
                transformed = ops(image, names, skew_estimate)
                measured = score(transformed)
            except Exception as exc:  # noqa: BLE001
                measured = {"error": str(exc)}
            candidates.append(
                {
                    "ops": list(names),
                    "result": measured,
                    "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            )
        results.append(
            {
                "file": entry["file"],
                "variant": variant,
                "skew_estimate": skew_estimate,
                "baseline": base,
                "candidates": candidates,
            }
        )
        image.close()

    (HERE / "op_probe.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    for row in results:
        print(f"\n{row['file']}  skew_estimate={row['skew_estimate']}  base={row['baseline']}")
        for cand in row["candidates"]:
            print(f"   {'+'.join(cand['ops']) or 'none':<40} {cand['result']}")


if __name__ == "__main__":
    main()
