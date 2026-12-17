from uvie.adapters.mcp.server import build_default_server
srv = build_default_server()
print(srv._registry._allowed_roots)
