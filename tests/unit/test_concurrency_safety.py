"""Mocked concurrency-safety tests for the sequential MCP tool boundary (G-10).

No real model, network or heavy resource is used: fake services only. The
tests prove that overlapping callers (e.g. FastAPI threadpool requests) are
serialised at :class:`ToolRegistry` so the single-VLM-worker constraint holds.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pymupdf
from PIL import Image, ImageDraw

from uvie.adapters.mcp.tools import ToolRegistry


class _FakeResult:
    request_id = "00000000-0000-0000-0000-000000000001"
    api_version = "v2"
    task = "visual_question"
    summary = ""
    findings: list[Any] = []
    evidence: list[Any] = []
    measurements: dict[str, Any] = {}
    limitations: list[Any] = []
    model = None
    timing_ms: dict[str, Any] = {}

    def __init__(self, summary: str) -> None:
        self.summary = summary


class _ProbeImageService:
    """Fake image service that records overlap between concurrent calls."""

    def __init__(self, delay: float = 0.03, fail_first: bool = False) -> None:
        self._delay = delay
        self._fail_first = fail_first
        self._guard = threading.Lock()
        self._failed_once = False
        self.in_flight = 0
        self.max_in_flight = 0
        self.calls = 0

    def analyze(self, request: Any, asset: Any) -> Any:
        with self._guard:
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
            self.calls += 1
        try:
            time.sleep(self._delay)
            if self._fail_first and not self._failed_once:
                self._failed_once = True
                raise RuntimeError("injected failure")
            return _FakeResult(f"answer:{request.question}")
        finally:
            with self._guard:
                self.in_flight -= 1


class _FakeColorService:
    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        return {"algorithm": "median-cut", "colours": []}


class _FakeDocumentService:
    def read_document(self, asset: Any) -> dict[str, Any]:
        return {"engine": "tesseract", "text": "ocr text", "spans": []}


def _registry(tmp_path: Path, image_service: Any) -> ToolRegistry:
    return ToolRegistry(
        image_service=image_service,
        color_service=_FakeColorService(),
        document_service=_FakeDocumentService(),
        allowed_roots=[str(tmp_path)],
    )


def _image_file(tmp_path: Path) -> Path:
    path = tmp_path / "page.png"
    img = Image.new("RGB", (120, 140), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 80, 70], fill=(200, 30, 30))
    draw.text((12, 90), "CHART", fill=(0, 0, 0))
    img.save(path)
    return path


def _scanned_pdf(tmp_path: Path, image: Path) -> Path:
    path = tmp_path / "scanned.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_image(page.rect, filename=str(image))
    doc.save(str(path))
    doc.close()
    return path


def test_concurrent_visual_question_calls_are_serialized(tmp_path: Path) -> None:
    image = _image_file(tmp_path)
    service = _ProbeImageService(delay=0.04)
    registry = _registry(tmp_path, service)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(
                registry.call_tool,
                "uvie_visual_question",
                {"source": str(image), "question": f"q{i}"},
            )
            for i in range(4)
        ]
        responses = [future.result(timeout=10) for future in futures]

    assert all(response["status"] == "completed" for response in responses)
    assert service.calls == 4
    assert service.max_in_flight == 1
    assert {response["result"]["summary"] for response in responses} == {
        f"answer:q{i}" for i in range(4)
    }


def test_concurrent_pdf_requests_do_not_overlap_vlm_calls(tmp_path: Path) -> None:
    image = _image_file(tmp_path)
    pdf = _scanned_pdf(tmp_path, image)
    service = _ProbeImageService(delay=0.04)
    registry = _registry(tmp_path, service)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(
                registry.call_tool,
                "uvie_analyze_pdf",
                {"source": str(pdf), "max_vlm_pages": 1},
            )
            for _ in range(2)
        ]
        responses = [future.result(timeout=15) for future in futures]

    assert all(response["status"] == "completed" for response in responses)
    assert service.calls == 2
    assert service.max_in_flight == 1
    for response in responses:
        assert response["result"]["overall_status"] == "completed"
        assert response["result"]["processed_pages"] == 1


def test_call_lock_is_released_after_error(tmp_path: Path) -> None:
    image = _image_file(tmp_path)
    service = _ProbeImageService(delay=0.0, fail_first=True)
    registry = _registry(tmp_path, service)

    first = registry.call_tool("uvie_visual_question", {"source": str(image), "question": "boom"})
    second = registry.call_tool("uvie_visual_question", {"source": str(image), "question": "ok"})

    assert first["status"] == "error"
    assert second["status"] == "completed"
    assert second["result"]["summary"] == "answer:ok"
    assert service.calls == 2
