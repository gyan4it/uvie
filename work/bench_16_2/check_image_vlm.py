import os

os.environ["UVIE_ALLOWED_INPUT_ROOTS"] = r"C:/UVIE/workspace"

from uvie.adapters.mcp.server import build_default_server

registry = build_default_server()._registry
res = registry.call_tool(
    "uvie_analyze_image", {"source": r"C:\UVIE\workspace\a3d_cres_accepted_front.png"}
)
print(res["status"])
print("vlm:", res["result"]["perception"]["vlm"])
print("legacy_keys:", sorted(res["result"].keys()))
