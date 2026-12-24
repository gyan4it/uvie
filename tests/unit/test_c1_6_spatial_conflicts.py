from __future__ import annotations

from uvie.application.conflict_detection import compare_bboxes, detect_spatial_conflicts


def test_compare_bboxes_identical_overlap_containment_disjoint() -> None:
    assert compare_bboxes([0, 0, 10, 10], [0, 0, 10, 10]).relation == "identical"
    assert compare_bboxes([0, 0, 10, 10], [2, 2, 8, 8]).relation == "contains"
    assert compare_bboxes([2, 2, 8, 8], [0, 0, 10, 10]).relation == "contained"
    assert compare_bboxes([0, 0, 4, 4], [5, 5, 9, 9]).relation == "disjoint"
    assert compare_bboxes([0, 0, 5, 5], [3, 3, 8, 8]).relation == "overlap"


def test_compare_bboxes_invalid_and_coordinate_space() -> None:
    assert compare_bboxes([0, 0, 1, 1], None).supported is False
    assert (
        compare_bboxes([0, 0, 1, 1], [0, 0, 1, 1], space_a="pixel", space_b="pdf_points").supported
        is False
    )
    assert compare_bboxes([0, 0, 0, 10], [0, 0, 10, 10]).relation == "contained"
    result = compare_bboxes([0, 0, 10, 10], [2, 2, 8, 8])
    assert result.details["iou"] > 0


def test_detect_spatial_conflicts_and_indeterminate() -> None:
    conflicts, indeterminate = detect_spatial_conflicts(
        [{"bbox": [0, 0, 100, 100]}],
        [{"statement": "person", "bbox": [10, 10, 50, 50]}],
    )
    assert conflicts == []

    conflicts, indeterminate = detect_spatial_conflicts(
        [{"bbox": [0, 0, 100, 100]}],
        [{"statement": "person", "bbox": [200, 200, 250, 250]}],
    )
    assert conflicts[0]["type"] == "spatial_mismatch"

    conflicts, indeterminate = detect_spatial_conflicts(
        [{"bbox": [0, 0, 100, 100], "coordinate_space": "pixel"}],
        [{"statement": "person", "bbox": [10, 10, 50, 50], "coordinate_space": "pdf_points"}],
    )
    assert conflicts == []
    assert indeterminate[0]["reason"] == "incompatible_coordinate_space"

    conflicts, indeterminate = detect_spatial_conflicts(
        [{"name": "region_count", "value": 0}],
        [{"statement": "person", "bbox": [10, 10, 50, 50]}],
    )
    assert conflicts[0]["type"] == "spatial_mismatch"
