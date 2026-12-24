"""Conservative, rule-based evidence conflict detection for C1.6.

No LLM, paid API, or external service is used. Every comparison is based on
structured fields already present in the evidence. When the evidence cannot
support a defensible comparison, the result is explicitly indeterminate with a
reason rather than a guessed conflict.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

_MAX_PAIRWISE_COMPARISONS = 10_000


@dataclass(frozen=True)
class ComparisonResult:
    supported: bool
    relation: str
    reason: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


def _as_box(value: Any) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    if hasattr(value, "x_min"):
        try:
            return (
                float(value.x_min),
                float(value.y_min),
                float(value.x_max),
                float(value.y_max),
            )
        except (TypeError, ValueError):
            return None
    if isinstance(value, (list, tuple)) and len(value) == 4:
        try:
            return (float(value[0]), float(value[1]), float(value[2]), float(value[3]))
        except (TypeError, ValueError):
            return None
    if isinstance(value, dict):
        try:
            x1_raw = value.get("x_min", value.get("x1", value.get("left")))
            y1_raw = value.get("y_min", value.get("y1", value.get("top")))
            x2_raw = value.get("x_max", value.get("x2", value.get("right")))
            y2_raw = value.get("y_max", value.get("y2", value.get("bottom")))
            x1 = float(x1_raw) if x1_raw is not None else 0.0
            y1 = float(y1_raw) if y1_raw is not None else 0.0
            x2 = float(x2_raw) if x2_raw is not None else 0.0
            y2 = float(y2_raw) if y2_raw is not None else 0.0
            return (x1, y1, x2, y2)
        except (TypeError, ValueError):
            return None
    return None


def _normalise_box(box: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    x1, y1, x2, y2 = box
    return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


def _box_area(box: tuple[float, float, float, float]) -> float:
    x1, y1, x2, y2 = box
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def compare_bboxes(
    a: Any,
    b: Any,
    *,
    space_a: Any = None,
    space_b: Any = None,
) -> ComparisonResult:
    """Compare two bounding boxes without conflating coordinate spaces."""
    box_a = _as_box(a)
    box_b = _as_box(b)
    if box_a is None or box_b is None:
        return ComparisonResult(False, "indeterminate", "invalid_or_missing_box")
    if space_a is not None and space_b is not None and str(space_a) != str(space_b):
        return ComparisonResult(False, "indeterminate", "incompatible_coordinate_space")
    box_a = _normalise_box(box_a)
    box_b = _normalise_box(box_b)
    area_a = _box_area(box_a)
    area_b = _box_area(box_b)
    ix = max(0.0, min(box_a[2], box_b[2]) - max(box_a[0], box_b[0]))
    iy = max(0.0, min(box_a[3], box_b[3]) - max(box_a[1], box_b[1]))
    intersection = ix * iy
    union = area_a + area_b - intersection
    iou = intersection / union if union > 0 else 0.0
    if iou >= 1.0 - 1e-9 and area_a == area_b:
        return ComparisonResult(True, "identical", None, {"iou": iou})
    if (
        box_a[0] <= box_b[0]
        and box_a[1] <= box_b[1]
        and box_b[2] <= box_a[2]
        and box_b[3] <= box_a[3]
    ):
        return ComparisonResult(True, "contains", None, {"iou": iou})
    if (
        box_b[0] <= box_a[0]
        and box_b[1] <= box_a[1]
        and box_a[2] <= box_b[2]
        and box_a[3] <= box_b[3]
    ):
        return ComparisonResult(True, "contained", None, {"iou": iou})
    if intersection > 0:
        return ComparisonResult(True, "overlap", None, {"iou": iou})
    return ComparisonResult(True, "disjoint", None, {"iou": iou})


def _extract_bbox(item: dict[str, Any]) -> Any:
    return item.get("bbox") or item.get("box") or item.get("bounding_box")


def _extract_space(item: dict[str, Any]) -> Any:
    return item.get("coordinate_space") or item.get("space") or item.get("coordinate_space_a")


def detect_spatial_conflicts(
    cv_items: list[Any] | None = None,
    vlm_items: list[Any] | None = None,
    *,
    max_comparisons: int = _MAX_PAIRWISE_COMPARISONS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (conflicts, indeterminate) for VLM claims versus CV measurements."""
    cv_items = [_to_dict(x) for x in (cv_items or [])]
    vlm_items = [_to_dict(x) for x in (vlm_items or [])]
    conflicts: list[dict[str, Any]] = []
    indeterminate: list[dict[str, Any]] = []
    comparisons = 0
    for claim in vlm_items:
        claim_box = _extract_bbox(claim)
        if claim_box is None:
            continue
        has_overlap = False
        claim_had_indeterminate = False
        for measurement in cv_items:
            measurement_box = _extract_bbox(measurement)
            if measurement_box is None:
                continue
            comparisons += 1
            if comparisons > max_comparisons:
                indeterminate.append(
                    {
                        "type": "spatial_indeterminate",
                        "reason": "comparison_limit_exceeded",
                        "claim": claim.get("statement", claim.get("label", "")),
                    }
                )
                return conflicts, indeterminate
            result = compare_bboxes(
                claim_box,
                measurement_box,
                space_a=_extract_space(claim),
                space_b=_extract_space(measurement),
            )
            if not result.supported:
                claim_had_indeterminate = True
                indeterminate.append(
                    {
                        "type": "spatial_indeterminate",
                        "reason": result.reason,
                        "claim": claim.get("statement", claim.get("label", "")),
                    }
                )
                continue
            if result.relation in ("overlap", "contains", "contained", "identical"):
                has_overlap = True
                break
        if cv_items and not has_overlap and not claim_had_indeterminate:
            conflicts.append(
                {
                    "type": "spatial_mismatch",
                    "claim": claim.get("statement", claim.get("label", "")),
                    "status": "contradicted",
                    "resolution": "none; both values preserved",
                }
            )
    return conflicts, indeterminate


def _to_dict(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "__dataclass_fields__"):
        result = {}
        for key in item.__dataclass_fields__:
            value = getattr(item, key)
            if hasattr(value, "value"):
                value = value.value
            result[key] = value
        return result
    return {"value": item}


# ---- Units ------------------------------------------------------------------

_UNIT_FAMILIES: dict[str, str] = {
    "m": "length",
    "meter": "length",
    "meters": "length",
    "cm": "length",
    "centimeter": "length",
    "centimeters": "length",
    "mm": "length",
    "millimeter": "length",
    "millimeters": "length",
    "kg": "mass",
    "kilogram": "mass",
    "kilograms": "mass",
    "g": "mass",
    "gram": "mass",
    "grams": "mass",
}

_UNIT_FACTORS: dict[str, float] = {
    "m": 1.0,
    "meter": 1.0,
    "meters": 1.0,
    "cm": 0.01,
    "centimeter": 0.01,
    "centimeters": 0.01,
    "mm": 0.001,
    "millimeter": 0.001,
    "millimeters": 0.001,
    "kg": 1.0,
    "kilogram": 1.0,
    "kilograms": 1.0,
    "g": 0.001,
    "gram": 0.001,
    "grams": 0.001,
}


def _normalise_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        try:
            number = float(value.strip())
        except (TypeError, ValueError):
            return None
        return number if math.isfinite(number) else None
    return None


def _semantic_key(item: dict[str, Any]) -> tuple[str, str] | None:
    entity = item.get("entity") or item.get("subject") or item.get("object")
    prop = item.get("property") or item.get("attribute") or item.get("field")
    if entity is None or prop is None:
        return None
    return (str(entity).strip().lower(), str(prop).strip().lower())


def _semantic_value(item: dict[str, Any]) -> Any:
    if "value" in item:
        return item.get("value")
    return item.get("measurement") or item.get("result")


def _convert_unit(value: float, unit: str | None, target: str | None) -> float | None:
    if unit is None or target is None or unit == target:
        return value
    source_unit = str(unit).strip().lower()
    target_unit = str(target).strip().lower()
    if _UNIT_FAMILIES.get(source_unit) != _UNIT_FAMILIES.get(target_unit):
        return None
    source_factor = _UNIT_FACTORS.get(source_unit)
    target_factor = _UNIT_FACTORS.get(target_unit)
    if source_factor is None or target_factor is None:
        return None
    return value * source_factor / target_factor


def detect_semantic_conflicts(
    items: list[Any] | None = None,
    *,
    tolerance: float = 1e-9,
    max_comparisons: int = _MAX_PAIRWISE_COMPARISONS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (conflicts, indeterminate) for comparable categorical/numeric claims."""
    items = [_to_dict(x) for x in (items or [])]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    conflicts: list[dict[str, Any]] = []
    indeterminate: list[dict[str, Any]] = []
    for item in items:
        key = _semantic_key(item)
        if key is None:
            continue
        if _semantic_value(item) is None:
            indeterminate.append(
                {
                    "type": "semantic_indeterminate",
                    "reason": "missing_value",
                    "entity": key[0],
                    "property": key[1],
                }
            )
        groups.setdefault(key, []).append(item)

    comparisons = 0
    for (entity, prop), group in groups.items():
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                comparisons += 1
                if comparisons > max_comparisons:
                    indeterminate.append(
                        {
                            "type": "semantic_indeterminate",
                            "reason": "comparison_limit_exceeded",
                            "entity": entity,
                            "property": prop,
                        }
                    )
                    return conflicts, indeterminate
                left = group[i]
                right = group[j]
                left_value = _semantic_value(left)
                right_value = _semantic_value(right)
                left_unit = left.get("unit")
                right_unit = right.get("unit")
                left_number = _normalise_number(left_value)
                right_number = _normalise_number(right_value)
                if left_value is None or right_value is None:
                    indeterminate.append(
                        {
                            "type": "semantic_indeterminate",
                            "reason": "missing_value",
                            "entity": entity,
                            "property": prop,
                        }
                    )
                    continue
                if left_number is not None and right_number is not None:
                    converted_right = _convert_unit(right_number, right_unit, left_unit)
                    if converted_right is None and right_unit != left_unit:
                        indeterminate.append(
                            {
                                "type": "semantic_indeterminate",
                                "reason": "incompatible_units",
                                "entity": entity,
                                "property": prop,
                                "left_unit": left_unit,
                                "right_unit": right_unit,
                            }
                        )
                        continue
                    if converted_right is not None:
                        right_number = converted_right
                    if abs(left_number - right_number) > tolerance * max(1.0, abs(left_number)):
                        conflicts.append(
                            {
                                "type": "semantic_conflict",
                                "entity": entity,
                                "property": prop,
                                "left_value": left_value,
                                "right_value": right_value,
                                "status": "contradicted",
                                "resolution": "none; both values preserved",
                            }
                        )
                else:
                    if left_value != right_value:
                        conflicts.append(
                            {
                                "type": "semantic_conflict",
                                "entity": entity,
                                "property": prop,
                                "left_value": left_value,
                                "right_value": right_value,
                                "status": "contradicted",
                                "resolution": "none; both values preserved",
                            }
                        )
    return conflicts, indeterminate


# ---- Temporal ----------------------------------------------------------------


def _parse_timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Interpret plain numbers as epoch seconds only when clearly large.
        if value > 10_000_000_000:
            return datetime.fromtimestamp(value / 1000.0, tz=UTC)
        if value > 1_000_000_000:
            return datetime.fromtimestamp(value, tz=UTC)
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    return None


def _event_time(item: dict[str, Any]) -> datetime | None:
    for key in ("event_time", "observed_at", "timestamp", "time"):
        if key in item:
            parsed = _parse_timestamp(item.get(key))
            if parsed is not None:
                return parsed
    return None


def detect_temporal_conflicts(
    items: list[Any] | None = None,
    *,
    video_frames: list[Any] | None = None,
    max_comparisons: int = _MAX_PAIRWISE_COMPARISONS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (conflicts, indeterminate) for actual temporal evidence."""
    items = [_to_dict(x) for x in (items or [])]
    conflicts: list[dict[str, Any]] = []
    indeterminate: list[dict[str, Any]] = []

    # Interval validity.
    for item in items:
        start = _parse_timestamp(item.get("start_time") or item.get("start"))
        end = _parse_timestamp(item.get("end_time") or item.get("end"))
        if start is not None and end is not None and end < start:
            conflicts.append(
                {
                    "type": "temporal_conflict",
                    "subtype": "invalid_interval",
                    "entity": item.get("entity"),
                    "start": item.get("start_time", item.get("start")),
                    "end": item.get("end_time", item.get("end")),
                    "status": "contradicted",
                    "resolution": "none; both values preserved",
                }
            )
        if item.get("duration_ms") is not None or item.get("duration") is not None:
            duration = item.get("duration_ms", item.get("duration"))
            try:
                if float(duration) < 0:
                    conflicts.append(
                        {
                            "type": "temporal_conflict",
                            "subtype": "negative_duration",
                            "entity": item.get("entity"),
                            "duration": duration,
                            "status": "contradicted",
                            "resolution": "none; both values preserved",
                        }
                    )
            except (TypeError, ValueError):
                indeterminate.append(
                    {
                        "type": "temporal_indeterminate",
                        "reason": "invalid_duration",
                        "entity": item.get("entity"),
                    }
                )

    # Conflicting observations at the same event time.
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for item in items:
        entity = item.get("entity") or item.get("subject")
        timestamp = _event_time(item)
        if entity is None or timestamp is None:
            continue
        groups.setdefault((str(entity).strip().lower(), timestamp.isoformat()), []).append(item)

    comparisons = 0
    for (entity_key, timestamp_key), group in groups.items():
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                comparisons += 1
                if comparisons > max_comparisons:
                    indeterminate.append(
                        {
                            "type": "temporal_indeterminate",
                            "reason": "comparison_limit_exceeded",
                            "entity": entity,
                            "timestamp": timestamp,
                        }
                    )
                    return conflicts, indeterminate
                left_value = _semantic_value(group[i])
                right_value = _semantic_value(group[j])
                if left_value != right_value and left_value is not None and right_value is not None:
                    conflicts.append(
                        {
                            "type": "temporal_conflict",
                            "subtype": "same_time_value_mismatch",
                            "entity": entity_key,
                            "timestamp": timestamp_key,
                            "left_value": left_value,
                            "right_value": right_value,
                            "status": "contradicted",
                            "resolution": "none; both values preserved",
                        }
                    )

    # Video frame timestamp consistency.
    frames = [_to_dict(x) for x in (video_frames or [])]
    timestamps = []
    for frame in frames:
        value = frame.get("timestamp_ms", frame.get("timestamp"))
        if value is None:
            indeterminate.append(
                {
                    "type": "temporal_indeterminate",
                    "reason": "missing_frame_timestamp",
                    "frame": frame.get("frame_index", frame.get("source_name")),
                }
            )
            continue
        try:
            timestamps.append((frame, int(value)))
        except (TypeError, ValueError):
            indeterminate.append(
                {
                    "type": "temporal_indeterminate",
                    "reason": "invalid_frame_timestamp",
                    "frame": frame.get("frame_index", frame.get("source_name")),
                }
            )
    seen_timestamps: set[int] = set()
    for _frame, value in timestamps:
        if value in seen_timestamps:
            conflicts.append(
                {
                    "type": "temporal_conflict",
                    "subtype": "duplicate_timestamp",
                    "timestamp_ms": value,
                    "status": "contradicted",
                    "resolution": "none; both values preserved",
                }
            )
        seen_timestamps.add(value)
    ordered_values = [value for _, value in timestamps]
    if ordered_values != sorted(ordered_values):
        conflicts.append(
            {
                "type": "temporal_conflict",
                "subtype": "out_of_order_timestamps",
                "timestamps": ordered_values,
                "status": "contradicted",
                "resolution": "none; both values preserved",
            }
        )

    # Missing timestamps are indeterminate, not conflicts.
    if any(_event_time(item) is None for item in items if item.get("entity") is not None):
        indeterminate.append(
            {
                "type": "temporal_indeterminate",
                "reason": "missing_event_timestamp",
            }
        )
    return conflicts, indeterminate
