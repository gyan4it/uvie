"""End-to-end validation of upgraded UVIE capabilities (Phase 0-15)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from uvie.application.cache import CacheManager
from uvie.application.document_recreation_audit import DocumentRecreationAudit
from uvie.application.evidence_fusion import EvidenceFusion
from uvie.application.image_comparison import ImageComparator
from uvie.application.job_queue import JobQueue, JobStore
from uvie.application.output_validator import validate_model_output
from uvie.application.perception_adapter import to_perception_result
from uvie.application.routing import PolicyTaskRouter, RoutingPolicy
from uvie.domain.models import AnalysisResult, MediaAsset
from uvie.domain.perception_graph import build_perception_graph
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer
from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter
from uvie.media.pdf_ingestor import PdfIngestor
from uvie.media.tiling import TilingEngine

results: dict[str, Any] = {}


def make_image(path: Path, kind: str = "clean") -> None:
    if kind == "clean":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        cv2.rectangle(img, (20, 20), (80, 80), (255, 0, 0), -1)
        cv2.rectangle(img, (120, 120), (180, 180), (0, 255, 0), -1)
    elif kind == "blank":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
    else:
        img = np.full((200, 200, 3), 128, dtype=np.uint8)
    cv2.imwrite(str(path), img)


def make_pdf(path: Path) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=300, height=400)
    page.insert_text((20, 50), "Hello PDF")
    doc.save(path)
    doc.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        img_path = tmp / "sample.png"
        make_image(img_path, "clean")
        blank_path = tmp / "blank.png"
        make_image(blank_path, "blank")
        pdf_path = tmp / "sample.pdf"
        make_pdf(pdf_path)

        asset = MediaAsset(
            source_name="sample.png", mime_type="image/png", storage_ref=str(img_path)
        )

        # 1. Image quality
        q = ImageQualityAnalyzer().analyze(asset)
        results["image_quality"] = {
            "method": q["method"],
            "recommendations": q["recommendations"],
            "dimensions": q["dimensions"],
        }

        # 2. Layout geometry
        layout = OpenCVLayoutAnalyzer().analyze(asset)
        results["layout"] = {
            "region_count": layout["region_count"],
            "content_bbox": layout["content_bbox"],
            "margins_px": layout["margins_px"],
            "skew": layout["skew_angle_degrees"],
            "table_grid": layout["table_grid_candidate"],
        }

        # 3. Tiling
        tiles = TilingEngine(tile_size=100, overlap=10, max_tiles=4).plan(200, 200)
        results["tiling"] = {
            "tile_count": len(tiles),
            "first_tile": tiles[0].to_dict() if tiles else None,
        }

        # 4. PDF ingestion
        pdf_info = PdfIngestor().ingest(str(pdf_path))
        results["pdf_ingestion"] = {
            "page_count": pdf_info["page_count"],
            "page_type": pdf_info["pages"][0]["page_type"],
            "text_span_count": len(pdf_info["pages"][0]["text_spans"]),
        }

        # 5. Image comparison
        cmp_res = ImageComparator().compare(str(img_path), str(img_path), method="ssim")
        results["image_comparison"] = {
            "dimensions_match": cmp_res["dimensions_match"],
            "pixel_difference": cmp_res["pixel_difference"],
            "ssim": cmp_res.get("ssim"),
        }

        # 6. Job queue
        store = JobStore(tmp / "jobs")
        queue = JobQueue(store, max_workers=1)
        m = queue.create_job("fp", page_count=3)
        queue.run(m.job_id, lambda idx, man: None)
        results["job_queue"] = {
            "status": m.status if False else queue.store.load(m.job_id).status,
            "completed_pages": queue.store.load(m.job_id).completed_pages,
        }

        # 7. Cache
        cache = CacheManager(tmp / "cache")
        key = cache.fingerprint("x", 1)
        cache.put(key, {"ok": True})
        results["cache"] = {"hit": cache.get(key) == {"ok": True}}

        # 8. Evidence fusion
        fusion = EvidenceFusion().fuse(
            cv_measurements=[{"name": "w", "value": 200}],
            ocr_blocks=[{"text": "hi"}],
            vlm_claims=[{"statement": "hello"}],
            vlm_summary="1 region",
        )
        results["evidence_fusion"] = {
            "measured": len(fusion.measured),
            "ocr": len(fusion.ocr_detected),
            "vlm": len(fusion.model_inferred),
            "conflicts": len(fusion.conflicts),
        }

        # 9. Perception contract + graph
        legacy = AnalysisResult(summary="test", measurements={"count": 5})
        pr = to_perception_result(legacy, asset, job_id="v1")
        graph = build_perception_graph(pr)
        results["perception_contract"] = {
            "schema_version": pr.schema_version,
            "node_count": len(graph.to_dict()["nodes"]),
            "edge_count": len(graph.to_dict()["edges"]),
        }

        # 10. Output validator
        vo = validate_model_output({"summary": "ok", "findings": ["a"]})
        results["output_validator"] = {"summary": vo.summary, "findings": vo.findings}

        # 11. Routing
        PolicyTaskRouter(
            {"ollama": None} if False else {}, RoutingPolicy(fallback_to_capability_scan=True)
        )

        # Use a dummy adapter
        class _A:
            def capabilities(self):
                return {"tasks": ["image.analyze"]}

            def health_check(self):
                return {"status": "healthy"}

            def analyze_image(self, *a, **k):
                return None

            def analyze_video(self, *a, **k):
                return None

            def close(self):
                return None

        router2 = PolicyTaskRouter(
            {"ollama": _A()}, RoutingPolicy(task_to_adapter={"image.analyze": "ollama"})
        )
        from uvie.domain.enums import Task
        from uvie.domain.models import AnalysisRequest

        req = AnalysisRequest(task=Task.IMAGE_ANALYZE)
        results["routing"] = {
            "routed_to": router2.route(req),
            "supports": router2.supports("image.analyze"),
        }

        # 12. Document recreation audit
        # build a tiny docx
        from docx import Document as DocxDocument

        docx_path = tmp / "target.docx"
        d = DocxDocument()
        d.add_paragraph("DAV Public School, Cantt. Area, Gaya Jee")
        d.add_paragraph("1. Question one")
        d.save(docx_path)
        audit = DocumentRecreationAudit()
        report = audit.audit(str(pdf_path), str(docx_path))
        results["document_audit"] = {
            "overall": report["overall"],
            "text_missing": report["checks"]["text_content"]["missing_count"],
            "tables_source": report["checks"]["tables"]["source_table_count"],
        }

        # 13. OCR (if available)
        try:
            ocr = TesseractOCRAdapter(language="eng")
            health = ocr.health_check()
            results["ocr"] = {"status": health["status"], "engine": health["engine"]}
        except Exception as e:
            results["ocr"] = {"status": "error", "error": str(e)}

    print(json.dumps(results, indent=2, default=str))


if __name__ == "__main__":
    main()
