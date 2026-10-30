"""Unit tests for the deterministic colour palette analyser."""

from pathlib import Path

from PIL import Image

from uvie.domain.models import MediaAsset
from uvie.intelligence.cv import PillowColorAnalyzer


def _write_solid(path: Path, size: tuple[int, int], color: tuple[int, int, int]) -> None:
    Image.new("RGB", size, color=color).save(path, format="PNG")


def _write_quadrants(path: Path, size: tuple[int, int]) -> None:
    w, h = size
    img = Image.new("RGB", size)
    # Four quadrants with distinct colours.
    colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    for y in range(h):
        for x in range(w):
            quadrant = (y >= h // 2) * 2 + (x >= w // 2)
            img.putpixel((x, y), colours[quadrant])
    img.save(path, format="PNG")


def test_analyze_solid_colour(tmp_path: Path) -> None:
    path = tmp_path / "solid.png"
    _write_solid(path, (50, 50), (10, 20, 30))

    asset = MediaAsset(source_name="solid.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=8)

    assert result["algorithm"] == "median-cut"
    assert result["sampling"] == "all_pixels"
    assert result["colour_space"] == "RGB"
    assert result["total_pixels"] == 2500
    assert len(result["colours"]) == 1
    assert result["colours"][0]["rgb"] == [10, 20, 30]
    assert result["colours"][0]["hex"] == "#0a141e"
    assert result["colours"][0]["pixel_share"] == 1.0
    assert result["colours"][0]["hsv"] == [0.583333, 0.666667, 0.117647]


def test_analyze_quadrants(tmp_path: Path) -> None:
    path = tmp_path / "quadrants.png"
    _write_quadrants(path, (100, 100))

    asset = MediaAsset(source_name="quadrants.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=8)

    assert len(result["colours"]) == 4
    shares = sorted(c["pixel_share"] for c in result["colours"])
    # Each quadrant is one quarter of the image.
    for share in shares:
        assert abs(share - 0.25) < 0.01
    assert abs(sum(shares) - 1.0) < 0.01


def test_analyze_rgba_alpha_composited(tmp_path: Path) -> None:
    path = tmp_path / "rgba.png"
    img = Image.new("RGBA", (50, 50), (255, 0, 0, 128))
    img.save(path, format="PNG")

    asset = MediaAsset(source_name="rgba.png", mime_type="image/png", storage_ref=str(path))
    # White background: 255,0,0 at alpha 128 over white -> PIL integer math => (255, 127, 127)
    result = PillowColorAnalyzer(background=(255, 255, 255)).analyze(asset, palette_size=8)

    assert len(result["colours"]) == 1
    assert result["colours"][0]["rgb"] == [255, 127, 127]
    assert result["colours"][0]["pixel_share"] == 1.0


def test_palette_size_clamped(tmp_path: Path) -> None:
    path = tmp_path / "solid.png"
    _write_solid(path, (10, 10), (5, 5, 5))

    asset = MediaAsset(source_name="solid.png", mime_type="image/png", storage_ref=str(path))
    result = PillowColorAnalyzer().analyze(asset, palette_size=1000)

    assert result["palette_size"] == 256
    result_small = PillowColorAnalyzer().analyze(asset, palette_size=0)
    assert result_small["palette_size"] == 1


def test_analyze_missing_storage_ref_raises() -> None:
    asset = MediaAsset(source_name="missing.png", mime_type="image/png")
    try:
        PillowColorAnalyzer().analyze(asset, palette_size=8)
    except ValueError:
        return
    raise AssertionError("Expected ValueError for asset without storage reference")
