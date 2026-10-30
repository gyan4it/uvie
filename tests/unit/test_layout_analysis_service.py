"""Unit tests for the layout analysis application service."""

from typing import Any

from uvie.application.layout_analysis_service import LayoutAnalysisService
from uvie.domain.models import MediaAsset
from uvie.domain.ports import LayoutAnalyzer


class _FakeLayoutAnalyzer(LayoutAnalyzer):
    def __init__(self, result: dict[str, Any]) -> None:
        self._result = result
        self.called = False
        self.last_asset: MediaAsset | None = None

    def analyze(self, asset: MediaAsset) -> dict[str, Any]:
        self.called = True
        self.last_asset = asset
        return dict(self._result)

    def capabilities(self) -> dict[str, Any]:
        return {}

    def health_check(self) -> dict[str, Any]:
        return {}

    def close(self) -> None:
        return None


def test_analyze_layout_delegates_to_analyzer(tmp_path) -> None:
    expected = {
        "coordinate_space": "pixel",
        "source_dimensions": {"width": 100, "height": 100},
        "region_count": 1,
        "regions": [{"region_id": 0, "box": [10, 10, 40, 40]}],
        "alignment": {"tolerance_pixels": 4, "aligned_region_groups": {}},
        "spacing": {"horizontal_gaps_pixels": {}, "vertical_gaps_pixels": {}},
    }
    analyzer = _FakeLayoutAnalyzer(expected)
    service = LayoutAnalysisService(analyzer)

    path = tmp_path / "layout.png"
    path.write_bytes(b"data")
    asset = MediaAsset(source_name="layout.png", mime_type="image/png", storage_ref=str(path))

    result = service.analyze_layout(asset)

    assert analyzer.called is True
    assert analyzer.last_asset is asset
    assert result["coordinate_space"] == "pixel"
    assert result["source_dimensions"] == {"width": 100, "height": 100}
    assert result["region_count"] == 1
    assert result["regions"][0]["box"] == [10, 10, 40, 40]
