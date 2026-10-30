"""Unit tests for the UVIE Python SDK client."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import httpx
import pytest

# Make the standalone SDK package (sdk/python) importable in tests.
_SDK_ROOT = Path(__file__).resolve().parents[2] / "sdk" / "python"
if str(_SDK_ROOT) not in sys.path:
    sys.path.insert(0, str(_SDK_ROOT))

from client import UvieClient, UvieClientError  # noqa: E402


class _FakeImageService:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def analyze(self, request: Any, asset: Any) -> Any:
        self.calls.append({"request": request, "asset": asset})
        return _FakeResult()


class _FakeResult:
    request_id = "00000000-0000-0000-0000-000000000001"
    api_version = "v1"
    task = "image.analyze"
    summary = "A chart."
    findings = []
    evidence = []
    measurements = {}
    limitations = []
    model = None
    timing_ms = {}


def _make_inprocess_client(tmp_path, **services: Any) -> UvieClient:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    return UvieClient(
        services=services,
        allowed_roots=[str(tmp_path)],
    ), img


def test_client_requires_mode() -> None:
    with pytest.raises(UvieClientError):
        UvieClient()
    with pytest.raises(UvieClientError):
        UvieClient(base_url="http://127.0.0.1:8765", services={})


def test_inprocess_analyze_image(tmp_path) -> None:
    client, img = _make_inprocess_client(tmp_path, image_service=_FakeImageService())
    result = client.analyze_image(str(img), question="Describe it.", detail="high")
    assert result["status"] == "completed"
    assert result["result"]["summary"] == "A chart."
    assert len(client._services["image_service"].calls) == 1
    assert client._services["image_service"].calls[0]["request"].question == "Describe it."
    client.close()


def test_inprocess_extract_colors(tmp_path) -> None:
    class _FakeColorService:
        def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
            return {"algorithm": "median-cut", "colours": []}

    client, img = _make_inprocess_client(tmp_path, color_service=_FakeColorService())
    result = client.extract_colors(str(img), palette_size=4)
    assert result["status"] == "completed"
    assert result["result"]["algorithm"] == "median-cut"
    client.close()


def test_inprocess_read_document(tmp_path) -> None:
    class _FakeDocumentService:
        def read_document(self, asset: Any) -> dict[str, Any]:
            return {"engine": "tesseract", "text": "", "spans": []}

    client, img = _make_inprocess_client(tmp_path, document_service=_FakeDocumentService())
    result = client.read_document(str(img))
    assert result["status"] == "completed"
    assert result["result"]["engine"] == "tesseract"
    client.close()


def test_inprocess_analyze_layout(tmp_path) -> None:
    class _FakeLayoutService:
        def analyze_layout(self, asset: Any) -> dict[str, Any]:
            return {"coordinate_space": "pixel", "region_count": 0}

    client, img = _make_inprocess_client(tmp_path, layout_service=_FakeLayoutService())
    result = client.analyze_layout(str(img))
    assert result["status"] == "completed"
    assert result["result"]["coordinate_space"] == "pixel"
    client.close()


def test_inprocess_analyze_video(tmp_path) -> None:
    class _FakeVideoService:
        def analyze_video(
            self, asset: Any, max_frames: int = 12, fps: float = 1.0
        ) -> dict[str, Any]:
            return {"status": "completed", "frames": []}

    client, img = _make_inprocess_client(tmp_path, video_service=_FakeVideoService())
    result = client.analyze_video(str(img), max_frames=4, fps=2.0)
    assert result["status"] == "completed"
    assert result["frames"] == []
    client.close()


def test_inprocess_missing_service_raises(tmp_path) -> None:
    client, img = _make_inprocess_client(tmp_path)
    with pytest.raises(UvieClientError):
        client.analyze_image(str(img))
    client.close()


def test_http_mode_uses_transport(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/analyze/image"
        body = json.loads(request.content)
        assert body["source"] == str(img)
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "result": {"summary": "A chart.", "findings": []},
            },
        )

    transport = httpx.MockTransport(handler)
    client = UvieClient(base_url="http://127.0.0.1:8765")
    client._client = httpx.Client(base_url="http://127.0.0.1:8765", transport=transport)

    result = client.analyze_image(str(img), question="Q")
    assert result["result"]["summary"] == "A chart."
    client.close()


def test_health_http(tmp_path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "healthy", "service": "uvie"})

    transport = httpx.MockTransport(handler)
    client = UvieClient(base_url="http://127.0.0.1:8765")
    client._client = httpx.Client(base_url="http://127.0.0.1:8765", transport=transport)

    result = client.health()
    assert result["status"] == "healthy"
    client.close()
