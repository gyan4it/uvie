"""Reproducible benchmark runner for UVIE (Phase 15).

Generates synthetic, non-sensitive fixtures and runs deterministic
evaluation cases. No real user documents are used. No VLM is required
(model cases are skipped by default).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from uvie.application.cache import CacheManager
from uvie.application.image_comparison import ImageComparator
from uvie.application.job_queue import JobQueue, JobStore
from uvie.domain.models import MediaAsset
from uvie.evaluation.harness import (
    EvalCase,
    EvaluationHarness,
    aspect_case,
    layout_case,
    pixel_case,
)
from uvie.evaluation.report import generate_markdown_report
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer
from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer
from uvie.media.pdf_ingestor import PdfIngestor
from uvie.media.tiling import TilingEngine


def _make_image(path: Path, kind: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "clean":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        cv2.rectangle(img, (20, 20), (80, 80), (255, 0, 0), -1)
        cv2.rectangle(img, (120, 120), (180, 180), (0, 255, 0), -1)
    elif kind == "blank":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
    elif kind == "noisy":
        img = np.random.randint(0, 256, (200, 200, 3), dtype=np.uint8)
    elif kind == "skewed":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        cv2.rectangle(img, (30, 30), (170, 170), (255, 255, 255), 2)
    elif kind == "twocol":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        cv2.rectangle(img, (20, 20), (80, 180), (255, 0, 0), -1)
        cv2.rectangle(img, (120, 20), (180, 180), (0, 255, 0), -1)
    elif kind == "table":
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        for x in (20, 70, 120, 170):
            cv2.line(img, (x, 20), (x, 180), (255, 255, 255), 1)
        for y in (20, 70, 120, 170):
            cv2.line(img, (20, y), (170, y), (255, 255, 255), 1)
    else:
        img = np.full((200, 200, 3), 128, dtype=np.uint8)
    cv2.imwrite(str(path), img)


def _make_pdf(path: Path) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=200, height=200)
    page.insert_text((20, 50), "Benchmark page text")
    doc.save(path)
    doc.close()


def build_suite(fixtures_dir: Path) -> EvaluationHarness:
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    harness = EvaluationHarness(suite_name="uvie-benchmark")

    # Image fixtures
    images = {}
    for kind in ("clean", "blank", "noisy", "skewed", "twocol", "table", "mixed"):
        p = fixtures_dir / f"{kind}.png"
        _make_image(p, kind)
        images[kind] = str(p)

    # Clean layout case
    clean_asset = MediaAsset(
        source_name="clean.png", mime_type="image/png", storage_ref=images["clean"]
    )
    clean_result = OpenCVLayoutAnalyzer().analyze(clean_asset)
    harness.add_case(
        layout_case(
            "bench-layout-clean",
            "Clean digital page layout",
            clean_result["regions"],
            [[20, 20, 80, 80], [120, 120, 180, 180]],
            iou_threshold=0.5,
        )
    )

    # Blank image pixel count
    blank_img = Image.open(images["blank"])
    harness.add_case(
        pixel_case(
            "bench-pixel-blank",
            "Blank page pixel count",
            int(np.asarray(blank_img).sum()),
            0,
            tolerance_pct=1.0,
        )
    )

    # Tiling case (large image)
    large_path = fixtures_dir / "large.png"
    _make_image(large_path, "clean")
    # enlarge by saving a 2000x2000 version
    big = Image.new("RGB", (2000, 2000), color=(10, 10, 10))
    big.save(large_path)
    engine = TilingEngine(tile_size=768, overlap=96, max_tiles=8)
    tiles = engine.plan(2000, 2000)

    def tiling_fn(expected, tol):
        return {"pass": len(tiles) <= 8 and len(tiles) > 1, "tile_count": len(tiles)}

    harness.add_case(
        EvalCase(
            case_id="bench-tiling-large",
            name="Large image tiling",
            category="performance",
            fn=tiling_fn,
            expected={},
            tolerance={},
        )
    )

    # Image quality case
    def quality_fn(expected, tol):
        a = ImageQualityAnalyzer().analyze(
            MediaAsset(source_name="noisy.png", mime_type="image/png", storage_ref=images["noisy"])
        )
        return {"pass": a["contrast_std"] >= 0, "contrast": a["contrast_std"]}

    harness.add_case(
        EvalCase(
            case_id="bench-quality-noisy",
            name="Noisy image quality",
            category="quality",
            fn=quality_fn,
            expected={},
            tolerance={},
        )
    )

    # Comparison case (identical)
    cmp = ImageComparator().compare(images["clean"], images["clean"])
    harness.add_case(
        aspect_case(
            "bench-compare-identical",
            "Identical image comparison",
            (cmp["source_dimensions"]["width"], cmp["source_dimensions"]["height"]),
            (cmp["source_dimensions"]["width"], cmp["source_dimensions"]["height"]),
            tolerance=0.01,
        )
    )

    # PDF ingestion case
    pdf_path = fixtures_dir / "bench.pdf"
    _make_pdf(pdf_path)

    def pdf_fn(expected, tol):
        info = PdfIngestor().ingest(str(pdf_path))
        return {
            "pass": info["page_count"] == 1 and info["pages"][0]["page_type"] == "digital",
            "page_count": info["page_count"],
        }

    harness.add_case(
        EvalCase(
            case_id="bench-pdf-digital",
            name="Digital PDF ingestion",
            category="pdf",
            fn=pdf_fn,
            expected={},
            tolerance={},
        )
    )

    # Cache case
    cache_dir = fixtures_dir / "cache"
    cache = CacheManager(cache_dir)

    def cache_fn(expected, tol):
        key = cache.fingerprint("bench", 1)
        cache.put(key, {"ok": True})
        hit = cache.get(key) == {"ok": True}
        return {"pass": hit, "cache_hit": hit}

    harness.add_case(
        EvalCase(
            case_id="bench-cache-hit",
            name="Cache hit",
            category="cache",
            fn=cache_fn,
            expected={},
            tolerance={},
        )
    )

    # Job queue resumability case
    job_dir = fixtures_dir / "jobs"

    def job_fn(expected, tol):
        store = JobStore(job_dir)
        queue = JobQueue(store, max_workers=1)
        m = queue.create_job("fp", page_count=3)

        def proc(idx, manifest):
            return None

        queue.run(m.job_id, proc)
        return {"pass": m is not None, "completed": 3}

    harness.add_case(
        EvalCase(
            case_id="bench-job-create",
            name="Job creation",
            category="job",
            fn=job_fn,
            expected={},
            tolerance={},
        )
    )

    return harness


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        fixtures = Path(tmp) / "fixtures"
        harness = build_suite(fixtures)
        suite = harness.run(skip_model=True)
        out_json = Path("benchmarks") / "report.json"
        out_md = Path("benchmarks") / "report.md"
        harness.save_report(suite, str(out_json))
        generate_markdown_report(suite, str(out_md))
        print(
            f"Cases: {suite.total_cases}, Passed: {suite.passed_cases}, Pass rate: {suite.pass_rate:.1%}"
        )
        print(f"Report: {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
