from __future__ import annotations

import json
from pathlib import Path

rows = json.loads(
    (Path(__file__).resolve().parent / "ocr_results.json").read_text(encoding="utf-8")
)
header = f"{'variant':<12}{'blur':>9}{'bright':>8}{'contras':>9}{'skew':>8}{'noise':>8}{'edges':>8}"
print(header)
for r in rows:
    q = r["quality"]
    print(
        f"{r['variant']:<12}{q['blur_laplacian_variance']:>9.1f}"
        f"{q['brightness_mean']:>8.1f}{q['contrast_std']:>9.1f}"
        f"{q['skew_angle_degrees']:>8.2f}{q['noise_estimate']:>8.1f}"
        f"{q['text_readability_proxy']:>8.4f}"
    )

print()
for r in rows:
    print(
        f"{r['file']:<28} before conf={r['before']['mean_confidence']} "
        f"after conf={r['after']['mean_confidence']} "
        f"comparison={r['after'].get('preprocessing')}"
    )
