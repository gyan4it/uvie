"""Unit tests for the UVIE REST API routes using fake services."""

from typing import Any

from fastapi.testclient import TestClient

from uvie.api.app import create_app
from uvie.api.routes import create_router
from uvie.domain.config import UvieConfig


class _FakeImageService:
    def analyze(self, request: Any, asset: Any) -> Any:
        self.last_request = request
        self.last_asset = asset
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


class _FakeColorService:
    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        self.last_asset = asset
        self.last_palette_size = palette_size
        return {"algorithm": "median-cut", "colours": []}


class _FakeDocumentService:
    def read_document(self, asset: Any) -> dict[str, Any]:
        self.last_asset = asset
        return {"engine": "tesseract", "text": "", "spans": []}


class _FakeLayoutService:
    def analyze_layout(self, asset: Any) -> dict[str, Any]:
        self.last_asset = asset
        return {"coordinate_space": "pixel", "region_count": 0}


class _FakeVideoService:
    def analyze_video(self, asset: Any, max_frames: int = 12, fps: float = 1.0) -> dict[str, Any]:
        self.last_asset = asset
        self.last_max_frames = max_frames
        self.last_fps = fps
        return {"status": "completed", "frames": []}


def _build_client(allowed_roots: list[str]) -> tuple[TestClient, dict[str, Any]]:
    image_service = _FakeImageService()
    color_service = _FakeColorService()
    document_service = _FakeDocumentService()
    layout_service = _FakeLayoutService()
    video_service = _FakeVideoService()
    router = create_router(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        allowed_roots=allowed_roots,
    )
    app = create_app(
        config=UvieConfig(),
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        layout_service=layout_service,
        video_service=video_service,
        task_router=image_service,
        result_normalizer=image_service,
        adapters={},
        allowed_roots=allowed_roots,
    )
    app.include_router(router)
    services = {
        "image_service": image_service,
        "color_service": color_service,
        "document_service": document_service,
        "layout_service": layout_service,
        "video_service": video_service,
    }
    return TestClient(app), services


def test_health() -> None:
    client, _ = _build_client(["/allowed"])
    response = client.get("/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_analyze_image_valid(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    client, services = _build_client([str(tmp_path)])
    response = client.post(
        "/v1/analyze/image",
        json={"source": str(img), "question": "Describe it.", "detail": "high"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["summary"] == "A chart."
    svc = services["image_service"]
    assert svc.last_request.question == "Describe it."
    assert svc.last_request.options["detail"] == "high"


def test_analyze_image_outside_root_rejected(tmp_path) -> None:
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    client, _ = _build_client([str(tmp_path / "allowed")])
    response = client.post("/v1/analyze/image", json={"source": str(outside)})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "PATH_NOT_ALLOWED"


def test_extract_colors_valid(tmp_path) -> None:
    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    client, services = _build_client([str(tmp_path)])
    response = client.post("/v1/analyze/colors", json={"source": str(img), "palette_size": 4})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["algorithm"] == "median-cut"
    assert services["color_service"].last_palette_size == 4


def test_read_document_valid(tmp_path) -> None:
    img = tmp_path / "doc.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    client, services = _build_client([str(tmp_path)])
    response = client.post("/v1/analyze/document", json={"source": str(img)})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["engine"] == "tesseract"


def test_analyze_layout_valid(tmp_path) -> None:
    img = tmp_path / "layout.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    client, services = _build_client([str(tmp_path)])
    response = client.post("/v1/analyze/layout", json={"source": str(img)})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["result"]["coordinate_space"] == "pixel"


def test_analyze_video_valid(tmp_path) -> None:
    vid = tmp_path / "video.avi"
    vid.write_bytes(b"fake-video")
    client, services = _build_client([str(tmp_path)])
    response = client.post(
        "/v1/analyze/video",
        json={"source": str(vid), "max_frames": 4, "fps": 2.0},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["frames"] == []
    svc = services["video_service"]
    assert svc.last_max_frames == 4
    assert svc.last_fps == 2.0
