import json
import tempfile
from pathlib import Path

from uvie.application.cache import CacheManager
from uvie.application.job_queue import JobQueue, JobStore
from uvie.application.output_validator import validate_model_output
from uvie.media.pdf_ingestor import PdfIngestor
from uvie.security.path_validator import resolve_allowed_path

results = []


def record(name, fn):
    try:
        fn()
        results.append({"test": name, "status": "no_error (unexpected)"})
    except Exception as e:
        results.append(
            {"test": name, "status": "error", "type": type(e).__name__, "message": str(e)[:200]}
        )


# invalid path
record("invalid_path", lambda: resolve_allowed_path("/etc/passwd", [r"C:\UVIE\workspace"]))
# missing file
record("missing_file", lambda: PdfIngestor().ingest("C:/nope/missing.pdf"))
# invalid model JSON
record("invalid_model_json", lambda: validate_model_output("not json"))
# empty OCR result (simulate via adapter? skip, record as N/A)
results.append(
    {"test": "empty_ocr_result", "status": "N/A", "note": "covered by tesseract adapter tests"}
)


# cache corruption
def cache_corrupt():
    d = Path(tempfile.mkdtemp())
    (d / "cache").mkdir()
    (d / "cache" / "bad.json").write_text("{bad json", encoding="utf-8")
    cm = CacheManager(d / "cache")
    assert cm.get("bad") is None  # noqa: S101


record("cache_corruption", cache_corrupt)


# interrupted job
def interrupted_job():
    store = JobStore(Path(tempfile.mkdtemp()) / "jobs")
    q = JobQueue(store, max_workers=1)
    m = q.create_job("fp", page_count=3)

    def proc(idx, man):
        if idx == 1:
            raise RuntimeError("simulated failure")
        return None

    r = q.run(m.job_id, proc)
    assert r.status == "failed"  # noqa: S101
    assert 1 in r.failed_pages  # noqa: S101


record("interrupted_job", interrupted_job)

Path(r"C:\UVIE\uvie\docs\upgrade\phase-15.1\failure_results.json").write_text(
    json.dumps(results, indent=2), encoding="utf-8"
)
print(json.dumps(results, indent=2))
