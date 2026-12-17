from uvie.adapters.mcp.server import build_default_server
from uvie.security.path_validator import resolve_allowed_path
from uvie.domain.models import MediaAsset, AnalysisRequest
from uvie.domain.enums import Task

srv = build_default_server()
reg = srv._registry
path = resolve_allowed_path(r"C:\UVIE\workspace\gaptest\img.png", reg._allowed_roots)
asset = MediaAsset(source_name=path.name, storage_ref=str(path))
req = AnalysisRequest(task=Task.IMAGE_LAYOUT)
try:
    res = reg._image_service.analyze(req, asset)
    print("RESULT", res)
except Exception as e:
    import traceback
    traceback.print_exc()
    print("EXC", type(e).__name__, getattr(e, "code", None))
