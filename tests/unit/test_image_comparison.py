import numpy as np
from PIL import Image

from uvie.application.image_comparison import ImageComparator, ImageComparisonError


def _write(path, arr) -> None:
    Image.fromarray(arr.astype("uint8")).convert("L").save(path)


def test_identical_images(tmp_path) -> None:
    arr = np.full((64, 64), 128, dtype=np.uint8)
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    _write(p1, arr)
    _write(p2, arr)
    result = ImageComparator().compare(str(p1), str(p2))
    assert result["dimensions_match"] is True
    assert result["pixel_difference"] == 0.0
    assert "ssim" not in result


def test_ssim_identical(tmp_path) -> None:
    arr = np.full((64, 64), 128, dtype=np.uint8)
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    _write(p1, arr)
    _write(p2, arr)
    result = ImageComparator().compare(str(p1), str(p2), method="ssim")
    assert result["ssim"] is not None
    assert result["ssim"] > 0.99


def test_different_images(tmp_path) -> None:
    arr1 = np.zeros((64, 64), dtype=np.uint8)
    arr2 = np.full((64, 64), 255, dtype=np.uint8)
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    _write(p1, arr1)
    _write(p2, arr2)
    result = ImageComparator().compare(str(p1), str(p2))
    assert result["pixel_difference"] > 0.9


def test_dimension_mismatch_resizes(tmp_path) -> None:
    arr1 = np.full((64, 64), 100, dtype=np.uint8)
    arr2 = np.full((32, 32), 100, dtype=np.uint8)
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.png"
    _write(p1, arr1)
    _write(p2, arr2)
    result = ImageComparator().compare(str(p1), str(p2))
    assert result["dimensions_match"] is False
    assert result["resized_target"] is True


def test_missing_file_raises(tmp_path) -> None:
    p1 = tmp_path / "a.png"
    arr = np.full((10, 10), 1, dtype=np.uint8)
    _write(p1, arr)
    try:
        ImageComparator().compare(str(p1), str(tmp_path / "missing.png"))
    except ImageComparisonError:
        return
    raise AssertionError("expected ImageComparisonError")
