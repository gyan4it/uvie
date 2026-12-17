try:
    from uvie.adapters.mcp.server import build_default_server
    srv = build_default_server()
    print("SERVER OK", type(srv))
except Exception as e:
    import traceback
    traceback.print_exc()
