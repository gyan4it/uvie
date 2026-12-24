from __future__ import annotations

from uvie.application.conflict_detection import detect_temporal_conflicts


def test_temporal_conflict_same_time_and_order() -> None:
    conflicts, indeterminate = detect_temporal_conflicts(
        [
            {"entity": "person", "timestamp": "2024-01-01T00:00:00Z", "value": "standing"},
            {"entity": "person", "timestamp": "2024-01-01T00:00:00Z", "value": "sitting"},
        ]
    )
    assert conflicts[0]["subtype"] == "same_time_value_mismatch"

    conflicts, indeterminate = detect_temporal_conflicts(
        [
            {"entity": "person", "timestamp": "2024-01-01T00:00:00Z", "value": "standing"},
            {"entity": "person", "timestamp": "2024-01-01T00:00:01Z", "value": "sitting"},
        ]
    )
    assert conflicts == []


def test_temporal_invalid_intervals_and_negative_duration() -> None:
    conflicts, _ = detect_temporal_conflicts(
        [{"entity": "clip", "start": "2024-01-01T00:00:02Z", "end": "2024-01-01T00:00:01Z"}]
    )
    assert conflicts[0]["subtype"] == "invalid_interval"

    conflicts, _ = detect_temporal_conflicts(
        [{"entity": "clip", "duration_ms": -5, "timestamp": "2024-01-01T00:00:00Z"}]
    )
    assert conflicts[0]["subtype"] == "negative_duration"


def test_temporal_video_frames_duplicate_and_order() -> None:
    conflicts, indeterminate = detect_temporal_conflicts(
        [], video_frames=[{"timestamp_ms": 100}, {"timestamp_ms": 100}]
    )
    assert conflicts[0]["subtype"] == "duplicate_timestamp"

    conflicts, indeterminate = detect_temporal_conflicts(
        [], video_frames=[{"timestamp_ms": 200}, {"timestamp_ms": 100}]
    )
    assert conflicts[0]["subtype"] == "out_of_order_timestamps"

    conflicts, indeterminate = detect_temporal_conflicts(
        [], video_frames=[{"timestamp_ms": 100}, {"timestamp_ms": 200}]
    )
    assert conflicts == []

    conflicts, indeterminate = detect_temporal_conflicts([], video_frames=[{"timestamp_ms": None}])
    assert indeterminate[0]["reason"] == "missing_frame_timestamp"


def test_temporal_missing_timestamps_are_indeterminate() -> None:
    conflicts, indeterminate = detect_temporal_conflicts(
        [{"entity": "person", "value": "standing"}]
    )
    assert conflicts == []
    assert indeterminate[0]["reason"] == "missing_event_timestamp"
