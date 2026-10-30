"""Unit tests for the colour analysis application service."""

from typing import Any

from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.domain.models import MediaAsset
from uvie.domain.ports import ColorAnalyzer


class _FakeColorAnalyzer(ColorAnalyzer):
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result
        self.called = False
        self.last_asset: MediaAsset | None = None
        self.last_palette_size: int | None = None

    def analyze(self, asset: MediaAsset, palette_size: int) -> dict[str, Any]:
        self.called = True
        self.last_asset = asset
        self.last_palette_size = palette_size
        return dict(self._result)


def test_analyze_colors_delegates_to_analyzer(tmp_path) -> None:
    expected = {
        "algorithm": "median-cut",
        "colours": [{"rgb": [10, 20, 30], "pixel_share": 1.0}],
    }
    analyzer = _FakeColorAnalyzer(expected)
    service = ColorAnalysisService(analyzer)

    path = tmp_path / "img.png"
    path.write_bytes(b"data")
    asset = MediaAsset(source_name="img.png", mime_type="image/png", storage_ref=str(path))
    result = service.analyze_colors(asset, palette_size=4)

    assert result["algorithm"] == "median-cut"
    assert result["colours"][0]["pixel_share"] == 1.0
    assert analyzer.called is True
    assert analyzer.last_asset is asset
    assert analyzer.last_palette_size == 4


def test_analyze_colors_default_palette_size() -> None:
    analyzer = _FakeColorAnalyzer({"colours": []})
    service = ColorAnalysisService(analyzer)

    asset = MediaAsset(source_name="img.png", mime_type="image/png")
    service.analyze_colors(asset)

    assert analyzer.last_palette_size == 8
