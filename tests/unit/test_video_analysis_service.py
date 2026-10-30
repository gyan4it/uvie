"""Unit tests for the video analysis application service."""

from typing import Any

from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.domain.models import MediaAsset
from uvie.domain.ports import VideoProcessor


class _FakeVideoProcessor(VideoProcessor):
    def __init__(self, probe_result: MediaAsset, frames: list[MediaAsset]) -> None:
        self._probe_result = probe_result
        self._frames = frames
        self.probed_path: str | None = None
        self.extracted_calls: list[tuple[MediaAsset, int, float]] = []
        self.cleaned: list[MediaAsset] = []

    def probe(self, path: str) -> MediaAsset:
        self.probed_path = path
        return self._probe_result

    def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float) -> list[MediaAsset]:
        self.extracted_calls.append((asset, max_frames, fps))
        return list(self._frames)

    def cleanup(self, asset: MediaAsset) -> None:
        self.cleaned.append(asset)

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


def test_analyze_video_returns_probe_and_frames(tmp_path) -> None:
    probe_asset = MediaAsset(
        source_name="video.avi",
        mime_type="video/mp4",
        width=64,
        height=48,
        duration_ms=3000,
        storage_ref=str(tmp_path / "video.avi"),
    )
    frame_asset = MediaAsset(
        source_name="frame_0000.png",
        mime_type="image/png",
        width=64,
        height=48,
        duration_ms=500,
        storage_ref=str(tmp_path / "frame_0000.png"),
    )
    processor = _FakeVideoProcessor(probe_asset, [frame_asset])
    service = VideoAnalysisService(processor)

    asset = MediaAsset(source_name="video.avi", mime_type="video/mp4")
    result = service.analyze_video(asset, max_frames=4, fps=2.0)

    assert result["status"] == "completed"
    assert result["source"]["width"] == 64
    assert result["source"]["height"] == 48
    assert result["source"]["duration_ms"] == 3000
    assert result["sampling"]["frame_count"] == 1
    assert result["sampling"]["requested_fps"] == 2.0
    assert result["frames"][0]["timestamp_ms"] == 500
    assert result["limitations"] == [
        "Sparse frame sampling is not continuous video perception.",
    ]
    assert processor.probed_path == "video.avi"
    assert len(processor.extracted_calls) == 1
    assert processor.extracted_calls[0][1] == 4
    assert processor.extracted_calls[0][2] == 2.0
