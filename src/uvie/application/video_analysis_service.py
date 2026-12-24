"""Video analysis application service.

Orchestrates video probing and bounded frame extraction. Frame results
carry their timestamp in ``duration_ms`` (milliseconds into the source).
VLM inference over sampled frames is delegated to a configured adapter;
when none is available the service reports sampled frames with an explicit
limitation so callers never mistake sparse sampling for full video
perception.

C1.4: the source video and every sampled frame get genuine domain
``Evidence`` identities, and each frame's ``parent_evidence_ids`` points at
the real source evidence. Temporal lineage uses the frame's actual
``timestamp_ms``; no parent id, hash or transformation is invented.
"""

from __future__ import annotations

import time
from collections.abc import Iterable
from typing import Any

from uvie.application.provenance_capture import (
    asset_source_hash,
    build_provenance,
    evidence_to_dict,
    merge_provenance_dict,
    normalize_parent_ids,
    source_evidence,
)
from uvie.domain.models import Evidence, MediaAsset
from uvie.domain.ports import VideoProcessor


class VideoAnalysisService:
    """Probe a video and extract a bounded, timestamped set of frames."""

    def __init__(self, video_processor: VideoProcessor) -> None:
        self._video_processor = video_processor

    def analyze_video(
        self,
        asset: MediaAsset,
        max_frames: int = 12,
        fps: float = 1.0,
        *,
        parent_evidence_ids: Iterable[Any] | None = None,
    ) -> dict[str, Any]:
        started = time.perf_counter()
        probe = self._video_processor.probe(asset.storage_ref or asset.source_name)
        frames = self._video_processor.extract_frames(asset, max_frames, fps)
        duration_ms = (time.perf_counter() - started) * 1000

        # Real video -> frame lineage. When the caller already holds parent
        # evidence (e.g. an orchestrator source record) it is reused; otherwise
        # a genuine source-evidence record for this video is created and emitted.
        source = None
        parents = normalize_parent_ids(parent_evidence_ids)
        if not parents:
            source = source_evidence(asset, kind="video_source", method="video_probe")
            parents = [source.str_id]

        sampling_method = "opencv_uniform_sampling"
        frame_evidence: list[Evidence] = []
        frame_dicts: list[dict[str, Any]] = []
        for frame in frames:
            record = Evidence(
                kind="video_frame",
                asset_ref=asset.asset_id,
                timestamp_ms=frame.duration_ms,
                method=sampling_method,
                parent_evidence_ids=list(parents),
            )
            frame_evidence.append(record)
            frame_dicts.append(
                {
                    "source_name": frame.source_name,
                    "mime_type": frame.mime_type,
                    "width": frame.width,
                    "height": frame.height,
                    "timestamp_ms": frame.duration_ms,
                    "storage_ref": frame.storage_ref,
                    "evidence_id": record.str_id,
                    "parent_evidence_ids": list(parents),
                }
            )

        provenance = build_provenance(
            engine=type(self._video_processor).__name__,
            method="video_probe_and_frame_sampling",
            adapter=type(self._video_processor).__name__,
            source_hash=asset_source_hash(asset),
            duration_ms=duration_ms,
            parent_evidence_ids=parents,
            transformation_history=[
                "video_probe",
                f"frame_sampling:{sampling_method}(max_frames={max_frames},fps={fps})",
            ],
        )
        result: dict[str, Any] = {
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
                "method": sampling_method,
                "limitation": "Sparse frame sampling is not continuous video perception.",
            },
            "frames": frame_dicts,
            "limitations": [
                "Sparse frame sampling is not continuous video perception.",
            ],
        }
        output = merge_provenance_dict(result, provenance)
        output["evidence"] = [
            evidence_to_dict(record)
            for record in ([source] if source is not None else []) + frame_evidence
        ]
        if source is not None:
            output["source_evidence"] = evidence_to_dict(source)
        return output
