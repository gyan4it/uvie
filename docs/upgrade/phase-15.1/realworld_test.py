"""Real-world validation using SET-3.pdf (authorized) and upgraded UVIE primitives."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import fitz
from PIL import Image

from uvie.media.pdf_ingestor import PdfIngestor
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
from uvie.media.tiling import TilingEngine
from uvie.application.image_comparison import ImageComparator
from uvie.application.document_recreation_audit import DocumentRecreationAudit
from uvie.application.job_queue import JobQueue, JobStore
from uvie.application.cache import CacheManager
from uvie.domain.models import MediaAsset

PDF = Path(r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27\QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.pdf")
DOCX = Path(r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27\outputs\QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.docx")
WORK = Path(r"C:\UVIE\workspace\phase15.1")
WORK.mkdir(parents=True, exist_ok=True)
PAGE_IMG = WORK / "page1.png"

# Rasterize page 1
doc = fitz.open(PDF)
page = doc[0]
pix = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
pix.save(PAGE_IMG)
doc.close()
print("Rasterized page 1:", PAGE_IMG, PAGE_IMG.stat().st_size, "bytes")

results = {}

# PDF ingestion
ing = PdfIngestor()
pdf_info = ing.ingest(str(PDF))
results["pdf_ingestion"] = {
    "page_count": pdf_info["page_count"],
    "page1_type": pdf_info["pages"][0]["page_type"],
    "page1_text_span_count": len(pdf_info["pages"][0]["text_spans"]),
    "page1_text_preview": pdf_info["pages"][0]["native_text"][:200],
}

asset = MediaAsset(source_name="page1.png", mime_type="image/png", storage_ref=str(PAGE_IMG))

# Image quality
q = ImageQualityAnalyzer().analyze(asset)
results["image_quality"] = {
    "dimensions": q["dimensions"],
    "blur": q["blur_laplacian_variance"],
    "brightness": q["brightness_mean"],
    "contrast": q["contrast_std"],
    "recommendations": q["recommendations"],
}

# Layout geometry
layout = OpenCVLayoutAnalyzer().analyze(asset)
results["layout"] = {
    "region_count": layout["region_count"],
    "content_bbox": layout["content_bbox"],
    "margins_px": layout["margins_px"],
    "connected_components": layout["connected_components"],
    "horizontal_lines": layout["horizontal_line_count"],
    "vertical_lines": layout["vertical_line_count"],
    "column_candidates": layout["column_candidates"],
    "table_grid_candidate": layout["table_grid_candidate"],
    "skew": layout["skew_angle_degrees"],
}

# OCR (real Tesseract)
ocr = TesseractOCRAdapter(language="eng")
ocr_result = ocr.extract(asset)
results["ocr"] = {
    "engine": ocr_result["engine"],
    "engine_version": ocr_result.get("engine_version"),
    "span_count": len(ocr_result["spans"]),
    "uncertain_count": len(ocr_result["uncertain"]),
    "text_preview": ocr_result["text"][:300],
    "coordinate_space": ocr_result["coordinate_space"],
    "provenance": ocr_result["provenance"],
}

# Tiling
tiles = TilingEngine(tile_size=768, overlap=96, max_tiles=8).plan(1530, 2520)
results["tiling"] = {"tile_count": len(tiles), "first_tile": tiles[0].to_dict() if tiles else None}

# Image comparison (page vs itself)
cmp_res = ImageComparator().compare(str(PAGE_IMG), str(PAGE_IMG), method="ssim")
results["image_comparison"] = {
    "dimensions_match": cmp_res["dimensions_match"],
    "pixel_difference": cmp_res["pixel_difference"],
    "ssim": cmp_res.get("ssim"),
}

# Job queue (3 pages)
store = JobStore(WORK / "jobs")
queue = JobQueue(store, max_workers=1)
m = queue.create_job("set3", page_count=3)
queue.run(m.job_id, lambda idx, man: None)
m2 = queue.store.load(m.job_id)
results["job_queue"] = {"status": m2.status, "completed": m2.completed_pages, "failed": m2.failed_pages}

# Cache
cache = CacheManager(WORK / "cache")
key = cache.fingerprint("set3", 1)
cache.put(key, {"ok": True})
results["cache"] = {"hit": cache.get(key) == {"ok": True}}

# Document recreation audit
audit = DocumentRecreationAudit()
report = audit.audit(str(PDF), str(DOCX))
results["document_audit"] = {
    "overall": report["overall"],
    "text_missing": report["checks"]["text_content"]["missing_count"],
    "text_extra": report["checks"]["text_content"]["extra_count"],
    "source_tables": report["checks"]["tables"]["source_table_count"],
    "docx_tables": report["checks"]["tables"]["docx_table_count"],
    "old_name_count": report["checks"]["school_name"]["old_name_count"],
    "new_name_count": report["checks"]["school_name"]["new_name_count"],
    "header_empty": report["checks"]["header_footer"]["header_empty"],
}

# Save
out_path = WORK / "realworld_results.json"
out_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
print(json.dumps(results, indent=2, default=str))
print("\nSaved:", out_path)