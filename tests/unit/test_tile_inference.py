"""Tests for Phase 16.3 Workstream A — actual VLM tile inference.

Hermetic: a fake per-tile callback stands in for the model, real PNG crops are
written by the runner and cleaned up, and coordinate mapping is asserted with
exact integers rather than tolerances.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.application.tile_inference import (
    _coverage_ratio,
    run_tile_inference,
    suppress_duplicate_regions,
)
from uvie.domain.errors import PATH_NOT_ALLOWED
from uvie.media.tiling import Tile, TilingEngine

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _image(path: Path, width: int = 400, height: int = 200) -> Path:
    Image.new("RGB", (width, height), color=(200, 210, 220)).save(path)
    return path


def _recording_analyzer(
    calls: list[tuple[int, tuple[int, int]]],
    *,
    fail_ids: set[int] | None = None,
    regions_for: dict[int, list[list[int]]] | None = None,
) -> Any:
    def analyze(path: Path, tile: Tile) -> tuple[str, list[dict[str, Any]]]:
        assert path.exists(), "crop file must exist when the worker is called"
        with Image.open(path) as crop:
            calls.append((tile.tile_id, crop.size))
        if fail_ids and tile.tile_id in fail_ids:
            raise RuntimeError(f"tile {tile.tile_id} failed")
        boxes = (regions_for or {}).get(tile.tile_id, [])
        return (
            f"summary of tile {tile.tile_id}",
            [{"box": box, "region_type": "region", "area": 10.0} for box in boxes],
        )

    return analyze


# --------------------------------------------------------------------------
# Engine behaviour
# --------------------------------------------------------------------------


def test_single_tile_is_not_executed(tmp_path: Path) -> None:
    source = _image(tmp_path / "small.png", 300, 200)
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=300,
        height=200,
        analyze_tile=_recording_analyzer(calls),
        tile_size=768,
    )

    assert result["executed"] is False
    assert result["status"] == "single_tile"
    assert calls == []
    assert result["tiles"][0]["status"] == "skipped"
    assert result["tiles"][0]["reason"].startswith("image fits in a single tile")


def test_tiles_are_inferred_sequentially_and_mapped(tmp_path: Path) -> None:
    source = _image(tmp_path / "wide.png")
    calls: list[tuple[int, tuple[int, int]]] = []
    regions_for = {0: [[10, 10, 40, 40]], 1: [[0, 0, 20, 20]]}

    result = run_tile_inference(
        source_path=source,
        width=400,
        height=200,
        analyze_tile=_recording_analyzer(calls, regions_for=regions_for),
        tile_size=200,
        overlap=50,
        max_tiles=8,
    )

    assert result["executed"] is True
    assert result["status"] == "completed"
    # Sequential: one call per planned tile, in deterministic tile order.
    assert [c[0] for c in calls] == [t["tile_id"] for t in result["tiles"]]
    assert len(calls) == result["tile_count"] > 1
    # Crop dimensions match the plan exactly.
    for tile_id, size in calls:
        planned = next(t for t in result["tiles"] if t["tile_id"] == tile_id)
        assert size == (planned["width"], planned["height"])

    boxes = {r["region_id"]: r["box"] for r in result["regions"]}
    # Tile 0 origin (0,0): local box maps to itself.
    origin0 = next(t for t in result["tiles"] if t["tile_id"] == 0)
    assert origin0["origin_x"] == 0
    assert boxes["t0-r0"] == [10, 10, 40, 40]
    # Tile 1 origin is offset by the overlap step; mapping must add the origin.
    origin1 = next(t for t in result["tiles"] if t["tile_id"] == 1)
    assert origin1["origin_x"] > 0
    assert boxes["t1-r0"] == [
        origin1["origin_x"],
        origin1["origin_y"],
        origin1["origin_x"] + 20,
        origin1["origin_y"] + 20,
    ]
    assert all(r["provenance"]["coordinate_space"] == "source_pixel" for r in result["regions"])
    assert all(r["method"] == "opencv_contours" for r in result["regions"])


def test_max_tiles_is_enforced(tmp_path: Path) -> None:
    source = _image(tmp_path / "big.png", 1200, 600)
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=1200,
        height=600,
        analyze_tile=_recording_analyzer(calls),
        tile_size=200,
        overlap=20,
        max_tiles=3,
    )

    assert result["tile_count"] == 3
    assert len(calls) == 3
    # A tight cap cannot cover a 1200x600 image with 3 tiles of 200 px.
    assert result["coverage_ratio"] < 0.5


def test_failed_tile_preserves_other_evidence(tmp_path: Path) -> None:
    source = _image(tmp_path / "wide.png")
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=400,
        height=200,
        analyze_tile=_recording_analyzer(calls, fail_ids={1}),
        tile_size=200,
        overlap=50,
        max_tiles=8,
    )

    assert result["executed"] is True
    assert result["status"] == "partial"
    assert 1 in result["tiles_failed"]
    assert 0 in result["tiles_succeeded"]
    assert result["claims"], "successful tile claims must be kept"
    failed = next(t for t in result["tiles"] if t["tile_id"] == 1)
    assert failed["status"] == "failed"
    assert "tile 1 failed" in failed["error"]


def test_all_tiles_failing_reports_failure(tmp_path: Path) -> None:
    source = _image(tmp_path / "wide.png")
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=400,
        height=200,
        analyze_tile=_recording_analyzer(calls, fail_ids={0, 1, 2}),
        tile_size=200,
        overlap=50,
        max_tiles=8,
    )

    assert result["status"] == "failed"
    assert result["tiles_succeeded"] == []
    assert result["claims"] == []


def test_deadline_skips_remaining_tiles(tmp_path: Path) -> None:
    source = _image(tmp_path / "wide.png")
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=400,
        height=200,
        analyze_tile=_recording_analyzer(calls),
        tile_size=200,
        overlap=50,
        max_tiles=8,
        deadline=0.0,  # already in the past
    )

    assert result["executed"] is True
    assert result["status"] == "failed"
    assert calls == []
    assert result["tiles_skipped"] == [0, 1, 2]
    assert all(t["reason"].startswith("document deadline") for t in result["tiles"])


def test_temp_crops_are_cleaned_up(tmp_path: Path) -> None:
    source = _image(tmp_path / "wide.png")
    work = tmp_path / "crops"
    calls: list[tuple[int, tuple[int, int]]] = []

    result = run_tile_inference(
        source_path=source,
        width=400,
        height=200,
        analyze_tile=_recording_analyzer(calls),
        tile_size=200,
        overlap=50,
        max_tiles=8,
        temp_dir=work,
    )

    assert result["cleanup"]["created"] == len(calls)
    assert result["cleanup"]["removed"] == result["cleanup"]["created"]
    assert list(work.glob("tile_*.png")) == []


def test_duplicate_regions_across_overlapping_tiles_are_suppressed() -> None:
    # Two tiles whose origins differ by 150 px; each reports the same source box.
    regions = [
        {"region_id": "t0-r0", "tile_id": 0, "box": [150, 0, 180, 20]},
        {"region_id": "t1-r0", "tile_id": 1, "box": [150, 0, 180, 20]},
        {"region_id": "t1-r1", "tile_id": 1, "box": [300, 0, 330, 20]},
    ]

    kept, suppressed = suppress_duplicate_regions(regions)

    assert [r["region_id"] for r in kept] == ["t0-r0", "t1-r1"]
    assert [r["region_id"] for r in suppressed] == ["t1-r0"]
    assert suppressed[0]["duplicate_of"] == "t0-r0"
    assert suppressed[0]["status"] == "suppressed_duplicate"


def test_same_tile_duplicates_are_not_suppressed() -> None:
    regions = [
        {"region_id": "t0-r0", "tile_id": 0, "box": [10, 10, 40, 40]},
        {"region_id": "t0-r1", "tile_id": 0, "box": [10, 10, 40, 40]},
    ]
    kept, suppressed = suppress_duplicate_regions(regions)
    assert len(kept) == 2
    assert suppressed == []


def test_coverage_ratio_is_one_for_full_plan() -> None:
    engine = TilingEngine(tile_size=100, overlap=10, max_tiles=64)
    tiles = engine.plan(250, 200)
    assert _coverage_ratio(tiles, 250, 200) == 1.0


# --------------------------------------------------------------------------
# MCP wiring
# --------------------------------------------------------------------------


class _FakeResult:
    request_id = "00000000-0000-0000-0000-000000000001"
    api_version = "v2"
    task = "image.analyze"
    findings: list[Any] = []
    evidence: list[Any] = []
    measurements: dict[str, Any] = {}
    limitations: list[Any] = []
    model = None
    timing_ms: dict[str, Any] = {}

    def __init__(self, summary: str) -> None:
        self.summary = summary


class _FakeImageService:
    def __init__(self) -> None:
        self.calls: list[Any] = []

    def analyze(self, request: Any, asset: Any) -> Any:
        self.calls.append(asset)
        return _FakeResult(f"tile {len(self.calls)}")


class _FakeColorService:
    def analyze_colors(self, asset: Any, palette_size: int) -> dict[str, Any]:
        return {"algorithm": "median-cut", "colours": []}


class _FakeDocumentService:
    def read_document(self, asset: Any) -> dict[str, Any]:
        return {"engine": "tesseract", "text": "", "spans": []}


def _registry(root: Path, image_service: Any) -> ToolRegistry:
    return ToolRegistry(
        image_service=image_service,
        color_service=_FakeColorService(),
        document_service=_FakeDocumentService(),
        allowed_roots=[str(root)],
    )


def test_analyze_image_without_tiles_is_unchanged(tmp_path: Path) -> None:
    source = _image(tmp_path / "large.png", 1200, 900)
    service = _FakeImageService()
    registry = _registry(tmp_path, service)

    result = registry.call_tool("uvie_analyze_image", {"source": str(source)})

    assert len(service.calls) == 1, "default behaviour stays one whole-image call"
    assert result["result"]["summary"] == "tile 1"
    assert result["result"]["perception"]["vlm"]["used"] is True
    assert result["result"]["perception"]["vlm"]["tiles"] is None


def test_analyze_image_with_tiles_runs_one_call_per_tile(tmp_path: Path) -> None:
    source = _image(tmp_path / "large.png", 1200, 900)
    service = _FakeImageService()
    registry = _registry(tmp_path, service)

    result = registry.call_tool("uvie_analyze_image", {"source": str(source), "tiles": True})

    perception = result["result"]["perception"]
    tiling = next(m for m in perception["measurements"] if m["name"] == "tiling")
    planned = tiling["value"]["tile_count"]
    assert planned > 1
    assert len(service.calls) == planned
    assert tiling["value"]["executed"] is True
    assert tiling["value"]["status"] == "completed"
    assert perception["vlm"]["tiles"]["executed"] is True
    assert len(perception["claims"]) == planned
    # Legacy contract still populated from aggregated tile evidence.
    assert "tile" in result["result"]["summary"]
    assert result["result"]["model"]["model_id"] == "tiled"


def test_analyze_image_tiles_respects_allowed_roots(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = _image(tmp_path / "outside.png")
    registry = _registry(allowed, _FakeImageService())

    result = registry.call_tool("uvie_analyze_image", {"source": str(outside), "tiles": True})

    assert result["error"]["code"] == PATH_NOT_ALLOWED.code


@pytest.mark.parametrize("value", [False, True])
def test_perceive_is_unaffected_by_tile_wiring(tmp_path: Path, value: bool) -> None:
    source = _image(tmp_path / "large.png", 1200, 900)
    service = _FakeImageService()
    registry = _registry(tmp_path, service)

    result = registry.call_tool("uvie_perceive", {"source": str(source)})

    assert len(service.calls) == 1
    assert result["result"]["vlm"]["tiles"] is None
    assert result["status"] == "completed"
