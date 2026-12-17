from uvie.adapters.mcp.server import build_default_server
from uvie.security.path_validator import resolve_allowed_path
srv = build_default_server()
reg = srv._registry
path = resolve_allowed_path(r"C:\UVIE\workspace\gaptest\img.png", reg._allowed_roots)
res = reg.call_tool("uvie_perceive", {"source": str(path), "question": "Describe."})
import json
r = res["result"]
print("regions:", len(r["regions"]))
print("text_blocks:", len(r["text_blocks"]))
print("measurements:", [m["name"] for m in r["measurements"]])
print("fusion:", r.get("fusion"))
print("graph nodes:", len(r.get("graph", {}).get("nodes", [])))
print("asset dims in perceive? width/height:", r["page"]["width"], r["page"]["height"])
