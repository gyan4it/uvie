import cv2
import numpy as np

from uvie.domain.models import MediaAsset
from uvie.intelligence.cv.image_quality import ImageQualityAnalyzer


def _write(path, img) -> None:
    cv2.imwrite(str(path), img)


def test_quality_metrics_present(tmp_path) -> None:
    path = tmp_path / "q.png"
    img = np.full((100, 100, 3), 128, dtype=np.uint8)
    _write(path, img)
    asset = MediaAsset(source_name="q.png", mime_type="image/png", storage_ref=str(path))
    result = ImageQualityAnalyzer().analyze(asset)
    assert result["method"] == "heuristic_opencv"
    assert "blur_laplacian_variance" in result
    assert "brightness_mean" in result
    assert "contrast_std" in result
    assert "noise_estimate" in result
    assert "skew_angle_degrees" in result
    assert "blockiness_proxy" in result
    assert "text_readability_proxy" in result
    assert isinstance(result["recommendations"], list)
    assert "note" in result


def test_quality_dark_image_recommends_brightness(tmp_path) -> None:
    path = tmp_path / "dark.png"
    img = np.full((100, 100, 3), 20, dtype=np.uint8)
    _write(path, img)
    asset = MediaAsset(source_name="dark.png", mime_type="image/png", storage_ref=str(path))
    result = ImageQualityAnalyzer().analyze(asset)
    assert any("dark" in r.lower() for r in result["recommendations"])


def test_quality_missing_storage_ref_raises() -> None:
    asset = MediaAsset(source_name="missing.png", mime_type="image/png")
    try:
        ImageQualityAnalyzer().analyze(asset)
    except ValueError:
        return
    raise AssertionError("expected ValueError")
