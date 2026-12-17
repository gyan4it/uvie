"""Unit tests for the deterministic layout analyser."""

import cv2
import numpy as np

from uvie.domain.models import MediaAsset
from uvie.intelligence.cv import OpenCVLayoutAnalyzer


def _write_rectangles(path, size, rectangles) -> None:
    """Draw filled rectangles on a blank image and save as PNG.

    ``size`` is (width, height), matching the MediaAsset dimension convention.
    """
    w, h = size
    img = np.zeros((h, w, 3), dtype=np.uint8)
    for x, y, rw, rh, color in rectangles:
        cv2.rectangle(img, (x, y), (x + rw, y + rh), color, -1)
    cv2.imwrite(str(path), img)


def test_analyze_layout_detects_regions(tmp_path) -> None:
    path = tmp_path / "layout.png"
    _write_rectangles(
        path,
        (200, 200),
        [
            (20, 20, 60, 60, (255, 0, 0)),
            (120, 120, 60, 60, (0, 255, 0)),
        ],
    )

    asset = MediaAsset(source_name="layout.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    assert result["coordinate_space"] == "pixel"
    assert result["source_dimensions"] == {"width": 200, "height": 200}
    assert result["region_count"] >= 2
    assert len(result["regions"]) >= 2
    for region in result["regions"]:
        assert region["space"] == "pixel"
        assert region["semantics"] == "unlabeled"
        box = region["box"]
        assert box[2] > box[0] and box[3] > box[1]


def test_analyze_layout_alignment_groups(tmp_path) -> None:
    path = tmp_path / "aligned.png"
    # Three rectangles sharing the same top edge -> aligned on top.
    _write_rectangles(
        path,
        (300, 100),
        [
            (20, 30, 50, 50, (255, 0, 0)),
            (100, 30, 50, 50, (0, 255, 0)),
            (180, 30, 50, 50, (0, 0, 255)),
        ],
    )

    asset = MediaAsset(source_name="aligned.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    alignment = result["alignment"]
    assert alignment["tolerance_pixels"] == 4
    # At least one side should have an alignment group with >1 region.
    any_group = any(
        len(group) > 1 for groups in alignment["aligned_region_groups"].values() for group in groups
    )
    assert any_group is True


def test_analyze_layout_spacing_reported(tmp_path) -> None:
    path = tmp_path / "spaced.png"
    _write_rectangles(
        path,
        (200, 100),
        [
            (10, 30, 40, 40, (255, 0, 0)),
            (70, 30, 40, 40, (0, 255, 0)),
        ],
    )

    asset = MediaAsset(source_name="spaced.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    spacing = result["spacing"]
    assert "horizontal_gaps_pixels" in spacing
    assert "vertical_gaps_pixels" in spacing
    hgaps = spacing["horizontal_gaps_pixels"]
    assert hgaps["count"] >= 1
    assert hgaps["min"] is not None and hgaps["min"] > 0


def test_analyze_layout_method_and_note(tmp_path) -> None:
    path = tmp_path / "layout.png"
    _write_rectangles(path, (100, 100), [(10, 10, 30, 30, (255, 0, 0))])

    asset = MediaAsset(source_name="layout.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    assert result["method"] == "opencv_contours"
    assert "unlabeled" in result["note"].lower()


def test_analyze_layout_missing_storage_ref_raises() -> None:
    asset = MediaAsset(source_name="missing.png", mime_type="image/png")
    try:
        OpenCVLayoutAnalyzer().analyze(asset)
    except ValueError:
        return
    raise AssertionError("Expected ValueError for asset without storage reference")


def test_analyze_layout_geometry_metrics(tmp_path) -> None:
    path = tmp_path / "geom.png"
    _write_rectangles(path, (100, 100), [(10, 10, 30, 30, (255, 0, 0))])

    asset = MediaAsset(source_name="geom.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    assert "content_bbox" in result
    assert result["content_bbox"] == [10, 10, 41, 41]
    assert result["margins_px"]["left"] == 10
    assert result["margins_px"]["top"] == 10
    assert "blank_area_ratio" in result
    assert 0.0 <= result["blank_area_ratio"] <= 1.0
    assert "connected_components" in result
    assert result["connected_components"] >= 1
    assert "horizontal_line_count" in result
    assert "vertical_line_count" in result
    assert "column_candidates" in result
    assert "overlap_area_px" in result
    assert "skew_angle_degrees" in result
    assert "table_grid_candidate" in result
    assert "graphic_region_count" in result


def test_analyze_layout_empty_image(tmp_path) -> None:
    path = tmp_path / "empty.png"
    img = np.zeros((50, 50, 3), dtype=np.uint8)
    cv2.imwrite(str(path), img)

    asset = MediaAsset(source_name="empty.png", mime_type="image/png", storage_ref=str(path))
    result = OpenCVLayoutAnalyzer().analyze(asset)

    assert result["content_bbox"] is None
    assert result["region_count"] == 0
    assert result["connected_components"] == 0
