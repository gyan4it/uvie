import json
import time
from pathlib import Path

import psutil

from uvie.application.image_comparison import ImageComparator
from uvie.domain.models import MediaAsset
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
from uvie.media.pdf_ingestor import PdfIngestor
from uvie.media.tiling import TilingEngine

img = Path(r"C:\UVIE\workspace\phase15.1\page1.png")
pdf = Path(
    r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27\QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.pdf"
)

asset = MediaAsset(source_name=img.name, mime_type="image/png", storage_ref=str(img))
proc = psutil.Process()


def measure(name, fn):
    rss0 = proc.memory_info().rss / (1024 * 1024)
    t0 = time.perf_counter()
    try:
        r = fn()
        ok = True
    except Exception as e:
        r = str(e)
        ok = False
    elapsed = (time.perf_counter() - t0) * 1000
    rss1 = proc.memory_info().rss / (1024 * 1024)
    return {
        "name": name,
        "ok": ok,
        "elapsed_ms": round(elapsed, 2),
        "rss_before_mb": round(rss0, 2),
        "rss_after_mb": round(rss1, 2),
        "result": (str(r)[:200] if not ok else "ok"),
    }


results = []
results.append(measure("image_quality", lambda: ImageQualityAnalyzer().analyze(asset)))
results.append(measure("layout", lambda: OpenCVLayoutAnalyzer().analyze(asset)))
results.append(measure("ocr", lambda: TesseractOCRAdapter(language="eng").extract(asset)))
results.append(measure("pdf_ingest", lambda: PdfIngestor().ingest(str(pdf))))
results.append(measure("tiling", lambda: TilingEngine().plan(1530, 2520)))
results.append(measure("compare", lambda: ImageComparator().compare(str(img), str(img))))
print(json.dumps(results, indent=2))
Path(r"C:\UVIE\uvie\docs\upgrade\phase-15.1\resource_results.json").write_text(
    json.dumps(results, indent=2), encoding="utf-8"
)
