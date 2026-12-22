"""Real-world measurement harness for Phase 16.2 (uvie_analyze_pdf).

Runs the actual MCP tool via the default server registry against real PDFs,
records wall time, per-page timings, VLM selection, resource fields, and
process peak RSS. Writes JSON results under work/bench_16_2/.

Usage:  python work/bench_16_2/measure.py <case>
Cases:  digital | mixed | scanned | scanned2p
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("UVIE_ALLOWED_INPUT_ROOTS", r"C:/UVIE/workspace")

CASES = {
    "digital": {"source": r"C:\UVIE\workspace\SET1_digital.pdf", "max_pages": 25},
    "mixed": {"source": r"C:\UVIE\workspace\SET3.pdf", "max_pages": 14},
    "scanned": {"source": r"C:\UVIE\workspace\SET3_scanned_p1.pdf", "max_pages": 2},
    "scanned2p": {"source": r"C:\UVIE\workspace\SET3_scanned_2p.pdf", "max_pages": 2},
}

OUT_DIR = Path(__file__).resolve().parent


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in CASES:
        print(f"usage: measure.py {{{'|'.join(CASES)}}}")
        return 2
    case = sys.argv[1]
    args = dict(CASES[case])

    import psutil

    from uvie.adapters.mcp.server import build_default_server

    process = psutil.Process()
    rss_before = process.memory_info().rss
    peak_rss = rss_before

    server = build_default_server()
    registry = server._registry

    started = time.perf_counter()
    # Sample RSS while the call runs using a lightweight thread.
    import threading

    stop = threading.Event()

    def _sample() -> None:
        nonlocal peak_rss
        while not stop.is_set():
            try:
                peak_rss = max(peak_rss, process.memory_info().rss)
            except Exception:  # noqa: S110
                pass
            stop.wait(0.25)

    sampler = threading.Thread(target=_sample, daemon=True)
    sampler.start()
    try:
        response = registry.call_tool("uvie_analyze_pdf", args)
    finally:
        stop.set()
        sampler.join(timeout=2)
        wall_ms = round((time.perf_counter() - started) * 1000, 1)

    payload = {
        "case": case,
        "arguments": args,
        "status": response.get("status"),
        "error": response.get("error"),
        "wall_ms": wall_ms,
        "rss_before_mb": round(rss_before / 1024 / 1024, 1),
        "peak_rss_mb": round(peak_rss / 1024 / 1024, 1),
        "result": response.get("result"),
    }
    out = OUT_DIR / f"{case}.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    result = response.get("result") or {}
    if response.get("status") != "completed":
        print(f"[{case}] FAILED: {response.get('error')}")
        return 1

    pages = result.get("pages", [])
    page_ms = [p.get("timing_ms", {}).get("page_processing_ms", 0) for p in pages]
    print(f"[{case}] wall={wall_ms} ms  peak_rss={payload['peak_rss_mb']} MB")
    print(
        f"[{case}] pages={result.get('processed_pages')}/{result.get('page_count')} "
        f"status={result.get('overall_status')}"
    )
    print(f"[{case}] classifications={result.get('page_classifications')}")
    print(
        f"[{case}] vlm_usage={result.get('vlm_usage', {}).get('pages_with_vlm')} "
        f"budget={result.get('vlm_usage', {}).get('budget')}"
    )
    print(f"[{case}] resource={result.get('resource')}")
    if page_ms:
        print(
            f"[{case}] page_ms min/avg/max = "
            f"{min(page_ms):.1f}/{sum(page_ms) / len(page_ms):.1f}/{max(page_ms):.1f}"
        )
    print(f"[{case}] wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
