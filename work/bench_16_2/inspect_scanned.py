import json
from pathlib import Path

base = Path(r"C:\UVIE\uvie\work\bench_16_2")
for case in ("scanned", "scanned2p"):
    data = json.loads((base / f"{case}.json").read_text(encoding="utf-8"))
    r = data["result"]
    print(
        f"== {case}: wall {data['wall_ms']} ms, peak {data['peak_rss_mb']} MB, rss_before {data['rss_before_mb']} MB"
    )
    print("   vlm_usage:", r["vlm_usage"])
    for p in r["pages"]:
        print(
            f"   p{p['page_number']} {p['classification']} score={p['complexity_score']:.3f} "
            f"img_area={p['image_area_ratio']} vlm={p['vlm']} "
            f"profile={p['processing_profile']} ms={p['timing_ms']['page_processing_ms']} "
            f"text_blocks={len(p['text_blocks'])} regions={len((p.get('perception') or {}).get('regions') or [])} "
            f"claims={[c['statement'][:60] for c in ((p.get('perception') or {}).get('claims') or [])]}"
        )
