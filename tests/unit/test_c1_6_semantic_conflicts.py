from __future__ import annotations

from uvie.application.conflict_detection import detect_semantic_conflicts


def test_semantic_conflict_genuine_and_compatible() -> None:
    conflicts, indeterminate = detect_semantic_conflicts(
        [
            {"entity": "chart", "property": "color", "value": "blue"},
            {"entity": "chart", "property": "color", "value": "red"},
        ]
    )
    assert conflicts[0]["type"] == "semantic_conflict"

    conflicts, indeterminate = detect_semantic_conflicts(
        [
            {"entity": "chart", "property": "color", "value": "blue"},
            {"entity": "chart", "property": "color", "value": "blue"},
        ]
    )
    assert conflicts == []


def test_semantic_numeric_tolerance_and_units() -> None:
    conflicts, indeterminate = detect_semantic_conflicts(
        [
            {"entity": "line", "property": "length", "value": 1.0, "unit": "m"},
            {"entity": "line", "property": "length", "value": 100.0, "unit": "cm"},
        ]
    )
    assert conflicts == []

    conflicts, indeterminate = detect_semantic_conflicts(
        [
            {"entity": "line", "property": "length", "value": 1.0, "unit": "m"},
            {"entity": "line", "property": "length", "value": 2.0, "unit": "m"},
        ]
    )
    assert conflicts[0]["type"] == "semantic_conflict"

    conflicts, indeterminate = detect_semantic_conflicts(
        [
            {"entity": "line", "property": "length", "value": 1.0, "unit": "m"},
            {"entity": "line", "property": "length", "value": 100.0, "unit": "kg"},
        ]
    )
    assert indeterminate[0]["reason"] == "incompatible_units"


def test_semantic_missing_values_are_indeterminate() -> None:
    conflicts, indeterminate = detect_semantic_conflicts([{"entity": "c", "property": "color"}])
    assert conflicts == []
    assert indeterminate[0]["reason"] == "missing_value"
