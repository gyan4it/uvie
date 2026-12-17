from uvie.adapters.mcp.server import build_default_server
srv = build_default_server()
import json
for i in range(1, 18):
    path = f'C:/Users/Gyan4/Desktop/digital literacy hindi visual working handbook/renders/p{i:03d}.png'
    res = srv._registry.call_tool('uvie_analyze_layout', {'source': path})
    print(f'p{i:03d}: {res.get("status")}')
