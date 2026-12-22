"""Runtime backward-compatibility check for the existing image MCP tools."""

import os

os.environ["UVIE_ALLOWED_INPUT_ROOTS"] = r"C:/UVIE/workspace"

from uvie.adapters.mcp.server import build_default_server

server = build_default_server()
registry = server._registry
print("tools:", len(registry.list_tools()))

image = r"C:\UVIE\workspace\sayam_test.png"
if not os.path.exists(image):
    import glob

    cands = []
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
        cands += glob.glob(rf"C:\UVIE\workspace\{ext}")
    image = cands[0]
print("image:", image)

res = registry.call_tool("uvie_analyze_image", {"source": image})
r = res.get("result", {})
print(
    "analyze_image:",
    res.get("status"),
    "legacy_keys=",
    sorted(
        k
        for k in r
        if k
        in (
            "request_id",
            "summary",
            "findings",
            "evidence",
            "measurements",
            "limitations",
            "task",
            "api_version",
        )
    ),
    "perception_schema=",
    (r.get("perception") or {}).get("schema_version"),
    "regions=",
    len((r.get("perception") or {}).get("regions") or []),
    "vlm_policy=",
    ((r.get("perception") or {}).get("vlm") or {}).get("policy"),
)

res = registry.call_tool("uvie_perceive", {"source": image})
r = res.get("result", {})
print(
    "perceive:",
    res.get("status"),
    "schema=",
    r.get("schema_version"),
    "vlm=",
    r.get("vlm"),
    "graph_nodes=",
    len(((r.get("graph") or {}).get("nodes")) or []),
)

res = registry.call_tool("uvie_tile_image", {"source": image, "max_tiles": 4})
print("tile_image:", res.get("status"), res.get("result", {}).get("tile_count"))

res = registry.call_tool("uvie_analyze_pdf", {"source": r"C:\UVIE\workspace\missing.pdf"})
print("missing_pdf:", res.get("status"), (res.get("error") or {}).get("code"))

res = registry.call_tool("uvie_analyze_pdf", {"source": r"C:\Windows\win.ini"})
print("restricted_path:", res.get("status"), (res.get("error") or {}).get("code"))

print("done")
