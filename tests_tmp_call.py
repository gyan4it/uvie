from uvie.adapters.mcp.server import build_default_server
srv = build_default_server()
res = srv._registry.call_tool("uvie_analyze_layout", {"source": r"C:\UVIE\workspace\gaptest\img.png"})
import json
print(json.dumps(res, indent=2, default=str)[:1000])
