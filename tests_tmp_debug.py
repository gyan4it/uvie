from uvie.adapters.mcp.server import build_default_server
srv = build_default_server()
reg = srv._registry
# resolve asset
asset = reg._resolve_asset if hasattr(reg, "_resolve_asset") else None
from uvie.security.path_validator import resolve_allowed_path
from uvie.domain.models import MediaAsset, AnalysisRequest
from uvie.domain.enums import Task
path = resolve_allowed_path(r"C:\UVIE\workspace\gaptest\img.png", reg._allowed_roots)
asset = MediaAsset(source_name=path.name, storage_ref=str(path))
req = AnalysisRequest(task=Task.IMAGE_ANALYZE, question="Describe.")
try:
    res = reg._image_service.analyze(req, asset)
    print("RESULT", res)
except Exception as e:
    import traceback
    traceback.print_exc()
    print("EXC TYPE", type(e).__name__, "code", getattr(e, "code", None))
