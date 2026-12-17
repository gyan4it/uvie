from uvie.adapters.mcp.server import build_default_server
srv = build_default_server()
tools = srv._registry.list_tools()
print([t['name'] for t in tools])
