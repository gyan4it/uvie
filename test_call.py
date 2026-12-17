from uvie.adapters.mcp.server import build_default_server
import json
srv = build_default_server()
res = srv._registry.call_tool('uvie_analyze_layout', {'source': r'C:\Users\Gyan4\Desktop\digital literacy hindi visual working handbook\renders\p001.png'})
print(json.dumps(res)[:200])
