"""Deterministic video probe and bounded frame sampling.

Uses OpenCV VideoCapture directly so no external ffmpeg binary is required.
Probes codec, dimensions, FPS and duration; extracts a bounded set of
frames with preserved timestamps to temp files tracked by TempStore.
"""

from __future__ import annotations

import os
from typing import Any

import cv2

from uvie.domain.models import MediaAsset
from uvie.domain.ports import VideoProcessor
from uvie.storage.temp_store import TempStore


class OpenCVVideoProcessor(VideoProcessor):
    """OpenCV-backed video probe and frame extractor."""

    def __init__(self, temp_store: TempStore | None = None) -> None:
        self._temp_store = temp_store or TempStore()
        self._created_temp_files: dict[str, Any] = {}

    def probe(self, path: str) -> MediaAsset:
        if not path or not os.path.exists(path):
            raise ValueError(f"Video file does not exist: {path}")

        cap = cv2.VideoCapture(path)
        try:
            if not cap.isOpened():
                raise ValueError(f"Cannot open video file: {path}")

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            source_fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            duration_ms = int((frame_count / source_fps) * 1000) if source_fps > 0 else 0
        finally:
            cap.release()

        return MediaAsset(
            source_name=os.path.basename(path),
            mime_type="video/mp4",
            width=width,
            height=height,
            duration_ms=duration_ms,
            storage_ref=path,
        )

    def extract_frames(self, asset: MediaAsset, max_frames: int, fps: float) -> list[MediaAsset]:
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        max_frames = max(1, min(max_frames, 120))
        if fps <= 0:
            fps = 1.0

        cap = cv2.VideoCapture(asset.storage_ref)
        try:
            if not cap.isOpened():
                raise ValueError(f"Cannot open video file: {asset.storage_ref}")

            source_fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            if source_fps <= 0:
                source_fps = 1.0

            # Frame interval so sampled rate does not exceed ``fps``.
            frame_interval = max(1, round(source_fps / fps))
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

            frames: list[MediaAsset] = []
            frame_index = 0
            extracted = 0

            while extracted < max_frames and frame_index < max(total_frames, 1):
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
                ok, image = cap.read()
                if not ok or image is None:
                    break

                timestamp_ms = cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0
                temp_file = self._temp_store.create_temp_file(suffix=".png", prefix="uvie_frame_")
                cv2.imwrite(str(temp_file.path), image)

                self._created_temp_files[str(temp_file.path)] = temp_file

                frames.append(
                    MediaAsset(
                        source_name=f"frame_{extracted:04d}.png",
                        mime_type="image/png",
                        width=image.shape[1],
                        height=image.shape[0],
                        duration_ms=int(timestamp_ms),
                        storage_ref=str(temp_file.path),
                    )
                )
                extracted += 1
                frame_index += frame_interval
        finally:
            cap.release()

        return frames

    def cleanup(self, asset: MediaAsset) -> None:
        storage_ref = asset.storage_ref
        if storage_ref is None:
            return
        temp_file = self._created_temp_files.get(storage_ref)
        if temp_file is not None:
            self._temp_store.cleanup_file(temp_file)
            self._created_temp_files.pop(storage_ref, None)
