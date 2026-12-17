import json
from pathlib import Path

base = Path(r"C:\UVIE\uvie\work\bench_16_2")
for case in ("digital", "mixed"):
    p = base / f"{case}.json"
    if not p.exists():
        continue
    data = json.loads(p.read_text(encoding="utf-8"))
    r = data["result"]
    print(f"== {case}: wall {data['wall_ms']} ms, peak {data['peak_rss_mb']} MB")
    print("   vlm_usage:", json.dumps(r["vlm_usage"], indent=None)[:400])
    for page in r["pages"]:
        sig = (page.get("perception") or {})
        print(
            f"   p{page['page_number']:>2} {page['classification']:<9} "
            f"score={page['complexity_score']:.3f} "
            f"img_area={page['image_area_ratio']:.3f} "
            f"imgs={page['image_count']} draws={page['drawing_count']} "
            f"text={len(page['native_text'])} "
            f"vlm={page['vlm']['used']} "
            f"profile={page['processing_profile']} "
            f"ms={page['timing_ms']['page_processing_ms']}"
        )
