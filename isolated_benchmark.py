import json, time, os, sys
sys.path.insert(0, "src")
from uvie.adapters.mcp.server import build_default_server

ASSETS = {"V01_simple_photo": "C:\\UVIE\\workspace\\a3d_cres_accepted_front.png", "V02_diagram": "C:\\UVIE\\workspace\\book_audit\\pages_fixed\\page_03.png", "V03_dense_page": "C:\\UVIE\\workspace\\book_audit\\pages_fixed\\page_08.png", "V04_figure_page": "C:\\UVIE\\workspace\\book_audit\\pages_fixed\\page_15.png", "V05_chart_table": "C:\\UVIE\\workspace\\SET3_p1_300dpi.png"}

server = build_default_server()
registry = server._registry

results = []
for name, path in ASSETS.items():
    print("\n=== %s ===" % name, flush=True)
    for rep in range(3):
        print("  Rep %d..." % (rep+1), flush=True)
        start = time.perf_counter()
        try:
            result = registry.call_tool("uvie_analyze_image", {"source": path, "question": "Describe what you see in this image.", "detail": "normal"})
            elapsed = time.perf_counter() - start
            res = result.get("result", {})
            summary = str(res.get("summary", ""))
            fusion = res.get("perception", {}).get("fusion", {}) or {}
            claims = res.get("perception", {}).get("claims", []) or []
            print("    Elapsed: %.2f s, Summary: %d chars, Claims: %d, Fusion conflicts: %d" % (elapsed, len(summary), len(claims), len(fusion.get("conflicts", []))))
            results.append({"asset": name, "path": path, "repetition": rep + 1, "elapsed": round(elapsed, 2), "status": result.get("status"), "summary_len": len(summary), "findings": len(res.get("findings", [])), "evidence": len(res.get("evidence", [])), "claims": len(claims), "fusion_conflicts": len(fusion.get("conflicts", [])), "model": str(res.get("model"))})
        except Exception as e:
            elapsed = time.perf_counter() - start
            print("    ERROR: %s" % str(e)[:100])
            results.append({"asset": name, "path": path, "repetition": rep+1, "elapsed": round(elapsed,2), "status": "error", "error": str(e)[:200]})

with open("isolated_benchmark_results.json", "w") as f:
    json.dump(results, f, indent=2)
print("\n=== ALL RESULTS ===")
for r in results:
    print(json.dumps(r))

total = len(results)
success = sum(1 for r in results if r.get("status") == "completed")
failed = sum(1 for r in results if r.get("status") != "completed")
print("Total runs:", total)
print("Successful:", success)
print("Failed:", failed)
print("Total elapsed:", round(sum(r.get("elapsed", 0) for r in results), 2), "s")
print("Avg elapsed:", round(sum(r.get("elapsed", 0) for r in results) / total, 2), "s")
print("Total claims:", sum(r.get("claims", 0) for r in results))