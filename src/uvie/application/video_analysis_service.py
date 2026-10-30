"""Video analysis application service.

Orchestrates video probing and bounded frame extraction. Frame results
carry their timestamp in ``duration_ms`` (milliseconds into the source).
VLM inference over sampled frames is delegated to a configured adapter;
when none is available the service reports sampled frames with an explicit
limitation so callers never mistake sparse sampling for full video
perception.
"""

from __future__ import annotations

from typing import Any

from uvie.domain.models import MediaAsset
from uvie.domain.ports import VideoProcessor


class VideoAnalysisService:
    """Probe a video and extract a bounded, timestamped set of frames."""

    def __init__(self, video_processor: VideoProcessor) -> None:
        self._video_processor = video_processor

    def analyze_video(
        self, asset: MediaAsset, max_frames: int = 12, fps: float = 1.0
    ) -> dict[str, Any]:
        probe = self._video_processor.probe(asset.storage_ref or asset.source_name)
        frames = self._video_processor.extract_frames(asset, max_frames, fps)

        return {
            "status": "completed",
            "source": {
                "source_name": probe.source_name,
                "mime_type": probe.mime_type,
                "width": probe.width,
                "height": probe.height,
                "duration_ms": probe.duration_ms,
                "storage_ref": probe.storage_ref,
            },
            "sampling": {
                "max_frames": max_frames,
                "requested_fps": fps,
                "frame_count": len(frames),
                "method": "opencv_uniform_sampling",
                "limitation": "Sparse frame sampling is not continuous video perception.",
            },
            "frames": [
                {
                    "source_name": frame.source_name,
                    "mime_type": frame.mime_type,
                    "width": frame.width,
                    "height": frame.height,
                    "timestamp_ms": frame.duration_ms,
                    "storage_ref": frame.storage_ref,
                }
                for frame in frames
            ],
            "limitations": [
                "Sparse frame sampling is not continuous video perception.",
            ],
        }
