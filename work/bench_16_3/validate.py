"""Phase 16.3 Workstream E — real-world validation harness.

Runs the *real* MCP tool registry (real Ollama VLM, real Tesseract, real
PyMuPDF) against staged assets in ``C:\\UVIE\\workspace`` and records wall
time, peak RSS, VLM/tile/OCR counts, and the full result for evidence.

Usage:  python work/bench_16_3/validate.py <case>

Cases: digital | mixed | derived_scan | long_scan | tiles | tile_partial |
       ocr | audit_set1 | audit_set3 | vlm_timeout | vlm_unavailable
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("UVIE_ALLOWED_INPUT_ROOTS", r"C:/UVIE/workspace;")

WORKSPACE = Path(r"C:\UVIE\workspace")
OUT_DIR = Path(__file__).resolve().parent / "validation_results"

CASES: dict[str, dict[str, Any]] = {
    "digital": {
        "tool": "uvie_analyze_pdf",
        "args": {"source": str(WORKSPACE / "SET1_digital.pdf"), "max_pages": 25},
        "expect": "25-page digital PDF; native text only, no VLM",
    },
    "mixed": {
        "tool": "uvie_analyze_pdf",
        "args": {"source": str(WORKSPACE / "SET3.pdf"), "max_pages": 14},
        "expect": "14-page mixed PDF; selective VLM on complex pages",
    },
    "derived_scan": {
        "tool": "uvie_analyze_pdf",
        "args": {"source": str(WORKSPACE / "SET3_scanned_2p.pdf"), "max_pages": 2},
        "expect": "derived 2-page scan; OCR + VLM",
    },
    "long_scan": {
        "tool": "uvie_analyze_pdf",
        "args": {
            "source": str(WORKSPACE / "SET3_derived_28p.pdf"),
            "max_pages": 28,
            "max_vlm_pages": 2,
            "total_timeout_s": 900,
        },
        "expect": "28-page derived scan (>25 pages); bounded VLM budget",
    },
    "tiles": {
        "tool": "uvie_analyze_image",
        "args": {
            "source": str(WORKSPACE / "SET3_p1_300dpi.png"),
            "question": "List the table column headings and the total marks.",
            "tiles": True,
        },
        "expect": "high-resolution page; sequential tile inference",
    },
    "tile_partial": {
        "tool": "uvie_analyze_image",
        "args": {
            "source": str(WORKSPACE / "SET3_p1_300dpi.png"),
            "question": "List the table column headings and the total marks.",
            "tiles": True,
        },
        "expect": "second tile fails; first tile evidence retained",
        "partial_failure": True,
    },
    "ocr": {
        "tool": "ocr_adaptive",
        "args": {
            "source": str(WORKSPACE / "SET3_p1_300dpi.png"),
        },
        "expect": "adaptive preprocessing decision + before/after comparison",
    },
    "audit_set1": {
        "tool": "uvie_audit_document",
        "args": {
            "source": str(WORKSPACE / "SET1_digital.pdf"),
            "target": str(WORKSPACE / "SET1_target.docx"),
        },
        "expect": "real SET-1 PDF vs recreated DOCX, with table detection",
    },
    "audit_set3": {
        "tool": "uvie_audit_document",
        "args": {
            "source": str(WORKSPACE / "SET3.pdf"),
            "target": str(WORKSPACE / "SET3_target.docx"),
        },
        "expect": "real SET-3 PDF vs recreated DOCX, with table detection",
    },
    "vlm_timeout": {
        "tool": "vlm_timeout",
        "args": {"timeout_seconds": 1},
        "expect": "real Ollama request exceeds 1 s and raises ModelTimeoutError",
    },
    "vlm_unavailable": {
        "tool": "vlm_unavailable",
        "args": {},
        "expect": "closed port raises AdapterUnavailableError, no silent success",
    },
}


class _FailSecondTile:
    """Wraps the real image service and fails only on the second VLM call."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.calls = 0

    def analyze(self, request: Any, asset: Any) -> Any:
        self.calls += 1
        if self.calls == 2:
            raise RuntimeError("simulated tile inference failure (validation only)")
        return self.inner.analyze(request, asset)


def _ocr_adaptive() -> dict[str, Any]:
    """Run the real adaptive OCR path on a degraded copy of a real page."""
    from PIL import Image, ImageEnhance

    from uvie.domain.models import MediaAsset
    from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

    source = WORKSPACE / "SET3_p1_300dpi.png"
    degraded = WORKSPACE / "SET3_p1_300dpi_derived_skew.png"
    with Image.open(source) as opened:
        image = opened.convert("L")
        image = image.rotate(3.0, resample=Image.Resampling.BICUBIC, fillcolor=255)
        image = ImageEnhance.Brightness(image).enhance(0.72)
        image.save(degraded)

    adapter = TesseractOCRAdapter(preprocess="adaptive", compare_preprocessing=True)
    asset = MediaAsset(source_name=degraded.name, mime_type="image/png", storage_ref=str(degraded))
    started = time.perf_counter()
    result = adapter.extract(asset)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "elapsed_ms": elapsed_ms,
        "asset": str(degraded),
        "provenance": "derived from SET3.pdf page 1 (rotated 3 deg, darkened 0.72)",
        "preprocessing": result.get("preprocessing"),
        "preprocessing_decision": result.get("preprocessing_decision"),
        "comparison": result.get("comparison"),
        "span_count": len(result.get("spans") or []),
        "text_length": len(result.get("text") or ""),
        "coordinate_transform": result.get("coordinate_transform"),
    }


def _vlm_timeout(timeout_seconds: int) -> dict[str, Any]:
    from uvie.adapters.models.ollama_adapter import OllamaAdapter
    from uvie.domain.models import MediaAsset

    adapter = OllamaAdapter(
        base_url="http://127.0.0.1:11434",
        model_id="qwen2.5vl:3b",
        timeout_seconds=timeout_seconds,
        max_input_dimension=512,
    )
    asset = MediaAsset(
        source_name="SET3_p1_300dpi.png",
        mime_type="image/png",
        storage_ref=str(WORKSPACE / "SET3_p1_300dpi.png"),
    )
    started = time.perf_counter()
    try:
        adapter.analyze_image(asset, "Describe this page.", {})
        outcome = {"raised": False}
    except Exception as exc:  # noqa: BLE001 - the measured outcome is the point
        outcome = {
            "raised": True,
            "type": type(exc).__name__,
            "code": getattr(exc, "code", None),
            "message": str(exc)[:300],
        }
    finally:
        adapter.close()
    outcome["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    outcome["timeout_seconds"] = timeout_seconds
    return outcome


def _vlm_unavailable() -> dict[str, Any]:
    from uvie.adapters.models.ollama_adapter import OllamaAdapter
    from uvie.domain.models import MediaAsset

    adapter = OllamaAdapter(
        base_url="http://127.0.0.1:9",
        model_id="qwen2.5vl:3b",
        timeout_seconds=5,
        max_input_dimension=256,
    )
    asset = MediaAsset(
        source_name="SET3_p1_300dpi.png",
        mime_type="image/png",
        storage_ref=str(WORKSPACE / "SET3_p1_300dpi.png"),
    )
    started = time.perf_counter()
    try:
        adapter.analyze_image(asset, "Describe this page.", {})
        outcome: dict[str, Any] = {"raised": False}
    except Exception as exc:  # noqa: BLE001
        outcome = {
            "raised": True,
            "type": type(exc).__name__,
            "code": getattr(exc, "code", None),
            "message": str(exc)[:300],
        }
    finally:
        adapter.close()
    outcome["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return outcome


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in CASES:
        print(f"usage: validate.py {{{'|'.join(CASES)}}}")
        return 2
    case = sys.argv[1]
    spec = CASES[case]
    tool = spec["tool"]
    args = spec["args"]

    import psutil

    from uvie.adapters.mcp.server import build_default_server

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    process = psutil.Process()
    rss_before = process.memory_info().rss
    peak_rss = rss_before
    stop = threading.Event()

    def _sample() -> None:
        nonlocal peak_rss
        while not stop.is_set():
            try:
                peak_rss = max(peak_rss, process.memory_info().rss)
            except Exception:  # noqa: S110
                pass
            stop.wait(0.25)

    sampler = threading.Thread(target=_sample, daemon=True)
    started = time.perf_counter()
    sampler.start()
    try:
        if tool == "ocr_adaptive":
            payload: dict[str, Any] = {"status": "completed", "result": _ocr_adaptive()}
        elif tool == "vlm_timeout":
            payload = {"status": "completed", "result": _vlm_timeout(args["timeout_seconds"])}
        elif tool == "vlm_unavailable":
            payload = {"status": "completed", "result": _vlm_unavailable()}
        else:
            server = build_default_server()
            registry = server._registry
            if spec.get("partial_failure"):
                registry._image_service = _FailSecondTile(registry._image_service)
            payload = registry.call_tool(tool, dict(args))
    finally:
        stop.set()
        sampler.join(timeout=2)
        wall_ms = round((time.perf_counter() - started) * 1000, 1)

    record = {
        "case": case,
        "tool": tool,
        "arguments": args,
        "expectation": spec["expect"],
        "status": payload.get("status"),
        "error": payload.get("error"),
        "wall_ms": wall_ms,
        "rss_before_mb": round(rss_before / 1024 / 1024, 1),
        "peak_rss_mb": round(peak_rss / 1024 / 1024, 1),
        "result": payload.get("result"),
    }
    out = OUT_DIR / (
        f"{case}_{os.environ['UVIE_VALIDATE_TAG']}.json"
        if os.environ.get("UVIE_VALIDATE_TAG")
        else f"{case}.json"
    )
    out.write_text(json.dumps(record, indent=2), encoding="utf-8")

    print(
        f"[{case}] status={record['status']} wall={wall_ms} ms peak_rss={record['peak_rss_mb']} MB"
    )
    result = payload.get("result")
    if isinstance(result, dict):
        if "page_count" in result:
            print(
                f"[{case}] pages={result.get('processed_pages')}/{result.get('page_count')} "
                f"overall={result.get('overall_status')} "
                f"classifications={result.get('page_classifications')} "
                f"vlm_pages={(result.get('vlm_usage') or {}).get('pages_with_vlm')}"
            )
            print(f"[{case}] resource={json.dumps(result.get('resource'))}")
        if "perception" in result:
            vlm = (result.get("perception") or {}).get("vlm") or {}
            print(f"[{case}] vlm_used={vlm.get('used')} tiles={json.dumps(vlm.get('tiles'))}")
        if "checks" in result:
            checks = result["checks"]
            print(
                f"[{case}] overall={result.get('overall')} "
                f"text={json.dumps({k: checks['text_content'].get(k) for k in ('source_line_count', 'docx_line_count', 'missing_count', 'extra_count', 'changed_count', 'granularity_matched_count')})} "
                f"tables={json.dumps(checks.get('tables'))}"
            )
        if "preprocessing_decision" in result:
            print(
                f"[{case}] applied={(result.get('preprocessing_decision') or {}).get('applied')} "
                f"comparison={json.dumps(result.get('comparison'))}"
            )
    if payload.get("status") != "completed":
        print(f"[{case}] ERROR: {payload.get('error')}")
    print(f"[{case}] wrote {out}")
    return 0 if payload.get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
