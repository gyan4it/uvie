import json
from pathlib import Path

base = Path(r"C:\UVIE\uvie\work\bench_16_2")
for case in ("digital", "mixed", "scanned", "scanned2p"):
    d = json.loads((base / f"{case}.json").read_text(encoding="utf-8"))
    r = d["result"]
    pages = r["pages"]
    scores = {p["page_number"]: p["complexity_score"] for p in pages}
    print(
        f"{case}: wall={d['wall_ms']} rss_before={d['rss_before_mb']} peak={d['peak_rss_mb']} "
        f"pages={r['processed_pages']}/{r['page_count']} status={r['overall_status']} "
        f"budget={r['vlm_usage']['budget']} vlm={r['vlm_usage']['pages_with_vlm']}"
    )
    print("  scores:", json.dumps(scores))
    print("  meta:", r["metadata"])
    print("  warnings:", r["warnings"], "errors:", r["errors"])
    print("  sizes:", {(p["width"], p["height"]) for p in pages})
    print("  text_blocks:", [len(p["text_blocks"]) for p in pages])
    print(
        "  claims:",
        {
            p["page_number"]: [
                c["statement"][:80] for c in ((p.get("perception") or {}).get("claims") or [])
            ]
            for p in pages
        },
    )
