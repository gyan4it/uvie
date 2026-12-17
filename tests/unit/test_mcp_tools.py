"""Unit tests for the MCP tool registry."""

from typing import Any

import pytest

from uvie.adapters.mcp.tools import (
    ToolRegistry,
    _error_response,
    _map_exception,
)
from uvie.domain.errors import (
    ADAPTER_UNAVAILABLE,
    INTERNAL_ERROR,
    MODEL_NOT_CONFIGURED,
    PATH_NOT_ALLOWED,
    TASK_UNSUPPORTED,
)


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


class _FakeColorService:
    def __init__(self) -> None:
        self.calls: list[tuple[Any, int]] = []

    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        self.calls.append((asset, palette_size))
        return {"algorithm": "median-cut", "colours": []}


class _FakeDocumentService:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    def read_document(self, asset: Any) -> dict[str, Any]:
        self.calls.append(asset)
        return {"engine": "tesseract", "text": "", "spans": []}


def _make_registry(
    image_service: Any | None = None,
    color_service: Any | None = None,
    document_service: Any | None = None,
    video_service: Any | None = None,
) -> ToolRegistry:
    return ToolRegistry(
        image_service=image_service or _FakeImageService(),
        color_service=color_service or _FakeColorService(),
        document_service=document_service or _FakeDocumentService(),
        allowed_roots=["/allowed"],
        video_service=video_service,
    )


def test_list_tools_returns_all_seven() -> None:
    registry = _make_registry()
    tools = registry.list_tools()
    assert len(tools) == 11
    names = {t["name"] for t in tools}
    assert names == {
        "uvie_analyze_image",
        "uvie_extract_colors",
        "uvie_read_document",
        "uvie_analyze_video",
        "uvie_visual_question",
        "uvie_analyze_layout",
        "uvie_compare_images",
        "uvie_perceive",
        "uvie_audit_document",
        "uvie_tile_image",
        "uvie_analyze_pdf",
    }
    for tool in tools:
        assert "inputSchema" in tool
        assert "description" in tool


def test_call_unknown_tool_returns_unsupported() -> None:
    registry = _make_registry()
    result = registry.call_tool("uvie_unknown_tool", {})
    assert result["status"] == "error"
    assert result["error"]["code"] == TASK_UNSUPPORTED.code


def test_call_analyze_image_routes(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:

    image_service = _FakeImageService()
    registry = _make_registry(image_service=image_service)

    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)

    # Allow any path under tmp_path.
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool(
        "uvie_analyze_image",
        {"source": str(img), "question": "Describe it.", "detail": "high"},
    )

    assert result["status"] == "completed"
    assert result["result"]["summary"] == "A chart."
    assert len(image_service.calls) == 1
    assert image_service.calls[0]["request"].question == "Describe it."
    assert image_service.calls[0]["request"].options["detail"] == "high"


def test_call_extract_colors(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:

    color_service = _FakeColorService()
    registry = _make_registry(color_service=color_service)

    img = tmp_path / "img.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool("uvie_extract_colors", {"source": str(img), "palette_size": 4})

    assert result["status"] == "completed"
    assert result["result"]["algorithm"] == "median-cut"
    assert len(color_service.calls) == 1
    assert color_service.calls[0][1] == 4


def test_call_read_document(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    document_service = _FakeDocumentService()
    registry = _make_registry(document_service=document_service)

    img = tmp_path / "doc.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool("uvie_read_document", {"source": str(img)})

    assert result["status"] == "completed"
    assert result["result"]["engine"] == "tesseract"
    assert len(document_service.calls) == 1


def test_call_outside_allowed_root_rejected(tmp_path) -> None:
    registry = _make_registry()
    registry._allowed_roots = [str(tmp_path / "allowed")]

    outside = tmp_path / "outside" / "img.png"
    outside.parent.mkdir()
    outside.write_bytes(b"\x89PNG\r\n\x1a\n")

    result = registry.call_tool("uvie_analyze_image", {"source": str(outside)})
    assert result["status"] == "error"
    assert result["error"]["code"] == PATH_NOT_ALLOWED.code


def test_error_response_shapes() -> None:
    err = _error_response("MEDIA_UNSUPPORTED", "bad format", False)
    assert err["status"] == "error"
    assert err["error"]["code"] == "MEDIA_UNSUPPORTED"
    assert err["error"]["message"] == "bad format"
    assert err["error"]["retryable"] is False


def test_map_exception_adapter_unavailable_retryable() -> None:
    result = _map_exception(
        type(
            "AdapterUnavailableError",
            (RuntimeError,),
            {
                "code": ADAPTER_UNAVAILABLE.code,
                "message": "down",
                "retryable": True,
                "__module__": "test",
                "__qualname__": "AdapterUnavailableError",
            },
        )()
    )
    assert result["error"]["code"] == ADAPTER_UNAVAILABLE.code
    assert result["error"]["retryable"] is True


def test_map_exception_internal_error() -> None:
    result = _map_exception(RuntimeError("boom"))
    assert result["error"]["code"] == INTERNAL_ERROR.code
    assert result["error"]["retryable"] is False


def test_map_exception_model_not_configured() -> None:
    result = _map_exception(
        type(
            "ModelNotConfiguredError",
            (RuntimeError,),
            {
                "code": MODEL_NOT_CONFIGURED.code,
                "message": "no model",
                "__module__": "test",
                "__qualname__": "ModelNotConfiguredError",
            },
        )()
    )
    assert result["error"]["code"] == MODEL_NOT_CONFIGURED.code
    assert result["error"]["retryable"] is False


class _FakeVideoService:
    """Fake video service returning a probe plus two sampled frames."""

    def __init__(self, frames: list[dict[str, Any]] | None = None) -> None:
        self.calls: list[tuple[Any, int, float]] = []
        self.frames = (
            frames
            if frames is not None
            else [
                {
                    "source_name": "frame_0000.png",
                    "mime_type": "image/png",
                    "width": 64,
                    "height": 48,
                    "timestamp_ms": 0.0,
                    "storage_ref": "C:/tmp/frame_0000.png",
                },
                {
                    "source_name": "frame_0001.png",
                    "mime_type": "image/png",
                    "width": 64,
                    "height": 48,
                    "timestamp_ms": 1000.0,
                    "storage_ref": "C:/tmp/frame_0001.png",
                },
            ]
        )

    def analyze_video(self, asset: Any, max_frames: int = 12, fps: float = 1.0) -> dict[str, Any]:
        self.calls.append((asset, max_frames, fps))
        return {
            "status": "completed",
            "source": {
                "source_name": "video.mp4",
                "mime_type": "video/mp4",
                "width": 64,
                "height": 48,
                "duration_ms": 2000,
                "storage_ref": asset.storage_ref,
            },
            "sampling": {
                "max_frames": max_frames,
                "requested_fps": fps,
                "frame_count": len(self.frames),
                "method": "opencv_uniform_sampling",
                "limitation": "Sparse frame sampling is not continuous video perception.",
            },
            "frames": list(self.frames),
            "limitations": ["Sparse frame sampling is not continuous video perception."],
        }


class _NoModelImageService:
    """Image service whose analyze() raises a model-not-configured error."""

    def analyze(self, request: Any, asset: Any) -> Any:
        exc = RuntimeError("no model")
        exc.code = MODEL_NOT_CONFIGURED.code  # type: ignore[attr-defined]
        exc.message = "no model"  # type: ignore[attr-defined]
        raise exc


def test_call_analyze_video_with_vlm(tmp_path) -> None:
    image_service = _FakeImageService()
    video_service = _FakeVideoService()
    registry = _make_registry(image_service=image_service, video_service=video_service)

    vid = tmp_path / "video.mp4"
    vid.write_bytes(b"fake-video")
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool(
        "uvie_analyze_video",
        {"source": str(vid), "question": "What happens?", "max_frames": 4, "fps": 2.0},
    )

    assert result["status"] == "completed"
    res = result["result"]
    assert res["source"]["source_name"] == "video.mp4"
    assert res["sampling"]["frame_count"] == 2
    assert res["vlm_used"] is True
    assert len(res["timeline"]) == 2
    assert res["timeline"][0]["observation"] == "A chart."
    assert res["timeline"][0]["timestamp_ms"] == 0.0
    assert res["timeline"][0]["source"] == "vlm"
    # Frame Q&A uses the question over the visual_question task.
    assert image_service.calls[0]["request"].question == "What happens?"
    assert str(image_service.calls[0]["request"].task) == "visual_question"
    # Sampling parameters are forwarded to the video service.
    assert video_service.calls[0][1] == 4
    assert video_service.calls[0][2] == 2.0


def test_call_analyze_video_without_vlm_is_graceful(tmp_path) -> None:
    image_service = _NoModelImageService()
    video_service = _FakeVideoService()
    registry = _make_registry(image_service=image_service, video_service=video_service)

    vid = tmp_path / "video.mp4"
    vid.write_bytes(b"fake-video")
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool(
        "uvie_analyze_video", {"source": str(vid), "question": "What happens?"}
    )

    assert result["status"] == "completed"
    res = result["result"]
    assert res["vlm_used"] is False
    assert res["timeline"] == []
    assert any("unavailable" in lim for lim in res["limitations"])


def test_call_analyze_video_without_service_reports_error(tmp_path) -> None:
    registry = _make_registry(video_service=None)

    vid = tmp_path / "video.mp4"
    vid.write_bytes(b"fake-video")
    registry._allowed_roots = [str(tmp_path)]

    result = registry.call_tool("uvie_analyze_video", {"source": str(vid)})
    assert result["status"] == "error"
    assert result["error"]["code"] == "VIDEO_NOT_CONFIGURED"
