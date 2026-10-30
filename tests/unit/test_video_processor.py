"""Unit tests for the deterministic video processor."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from uvie.domain.models import MediaAsset
from uvie.intelligence.video import OpenCVVideoProcessor


def _write_test_video(path: Path, size=(64, 48), frames=6, fps=2.0) -> None:
    fourcc = cv2.VideoWriter_fourcc(*"XVID")
    writer = cv2.VideoWriter(str(path), fourcc, fps, size)
    for i in range(frames):
        frame = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        cv2.rectangle(frame, (i * 8, i * 6), (i * 8 + 20, i * 6 + 20), (255, 0, 0), -1)
        writer.write(frame)
    writer.release()


def test_video_processor_probe(tmp_path: Path) -> None:
    path = tmp_path / "video.avi"
    _write_test_video(path, size=(64, 48), frames=6, fps=2.0)

    processor = OpenCVVideoProcessor()
    asset = processor.probe(str(path))

    assert asset.mime_type == "video/mp4"
    assert asset.width == 64
    assert asset.height == 48
    assert asset.duration_ms is not None
    assert asset.duration_ms > 0


def test_video_processor_extract_frames(tmp_path: Path) -> None:
    path = tmp_path / "video.avi"
    _write_test_video(path, size=(64, 48), frames=12, fps=4.0)

    processor = OpenCVVideoProcessor()
    asset = MediaAsset(source_name="video.avi", mime_type="video/mp4", storage_ref=str(path))
    frames = processor.extract_frames(asset, max_frames=4, fps=2.0)

    assert 1 <= len(frames) <= 4
    for frame in frames:
        assert frame.mime_type == "image/png"
        assert frame.width == 64
        assert frame.height == 48
        assert frame.duration_ms is not None
        assert frame.storage_ref is not None
        assert Path(frame.storage_ref).exists()
    # Timestamps should be non-decreasing (forward sampling).
    timestamps = [f.duration_ms for f in frames]
    assert timestamps == sorted(timestamps)


def test_video_processor_extract_frames_respects_max_frames(tmp_path: Path) -> None:
    path = tmp_path / "video.avi"
    _write_test_video(path, size=(64, 48), frames=30, fps=10.0)

    processor = OpenCVVideoProcessor()
    asset = MediaAsset(source_name="video.avi", mime_type="video/mp4", storage_ref=str(path))
    frames = processor.extract_frames(asset, max_frames=5, fps=10.0)

    assert len(frames) <= 5


def test_video_processor_cleanup_removes_temp_files(tmp_path: Path) -> None:
    path = tmp_path / "video.avi"
    _write_test_video(path, size=(32, 32), frames=4, fps=2.0)

    processor = OpenCVVideoProcessor()
    asset = MediaAsset(source_name="video.avi", mime_type="video/mp4", storage_ref=str(path))
    frames = processor.extract_frames(asset, max_frames=2, fps=2.0)

    assert len(frames) == 2
    for frame in frames:
        assert Path(frame.storage_ref).exists()

    for frame in frames:
        processor.cleanup(frame)

    for frame in frames:
        assert not Path(frame.storage_ref).exists()


def test_video_processor_missing_path_raises() -> None:
    processor = OpenCVVideoProcessor()
    with pytest.raises(ValueError):
        processor.probe("does_not_exist.avi")


def test_video_processor_extract_missing_storage_ref_raises() -> None:
    processor = OpenCVVideoProcessor()
    asset = MediaAsset(source_name="missing.avi", mime_type="video/mp4")
    with pytest.raises(ValueError):
        processor.extract_frames(asset, max_frames=2, fps=1.0)
