"""Sequential VLM tile inference with evidence-preserving coordinate mapping.

Phase 16.3 Workstream A. The adaptive tiling implementation in
:mod:`uvie.media.tiling` produced tile *plans* only; this module turns a plan
into actual per-tile inference while keeping a single model worker.

Design constraints (spec section 4 and 9):

* One worker. The caller injects ``analyze_tile``; this module never creates a
  second VLM client.
* Sequential execution, bounded buffers (one crop file at a time).
* Every tile-level box is mapped back to original-image coordinates with
  :meth:`TilingEngine.map_box`.
* A failing tile never discards successful evidence from other tiles.
* Temporary crop files are always removed, in ``finally``.
"""

from __future__ import annotations

import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from uvie.media.tiling import Tile, TilingEngine

# Callback contract: given a crop file and its tile plan, return the model
# summary for that tile plus any tile-local regions (box in tile pixels).
AnalyzeTile = Callable[[Path, Tile], tuple[str, list[dict[str, Any]]]]

DUPLICATE_IOU_THRESHOLD = 0.5


def _iou(a: list[float] | tuple[float, ...], b: list[float] | tuple[float, ...]) -> float:
    """Intersection-over-union of two ``[x0, y0, x1, y1]`` boxes."""
    ax0, ay0, ax1, ay1 = (float(v) for v in a[:4])
    bx0, by0, bx1, by1 = (float(v) for v in b[:4])
    inter_w = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    inter_h = max(0.0, min(ay1, by1) - max(ay0, by0))
    intersection = inter_w * inter_h
    if intersection <= 0.0:
        return 0.0
    area_a = max(0.0, ax1 - ax0) * max(0.0, ay1 - ay0)
    area_b = max(0.0, bx1 - bx0) * max(0.0, by1 - by0)
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def suppress_duplicate_regions(
    regions: list[dict[str, Any]],
    iou_threshold: float = DUPLICATE_IOU_THRESHOLD,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Drop regions repeated across overlapping tiles.

    Only regions originating from *different* tiles are candidates: identical
    boxes inside one tile are genuine detections, not overlap artefacts.
    The first region in deterministic tile order wins; the suppressed one is
    returned separately so the caller can report the count honestly.
    """
    kept: list[dict[str, Any]] = []
    suppressed: list[dict[str, Any]] = []
    for candidate in regions:
        box = candidate.get("box")
        if not box:
            kept.append(candidate)
            continue
        duplicate_of: dict[str, Any] | None = None
        for existing in kept:
            other = existing.get("box")
            if not other:
                continue
            if existing.get("tile_id") == candidate.get("tile_id"):
                continue
            if _iou(box, other) >= iou_threshold:
                duplicate_of = existing
                break
        if duplicate_of is None:
            kept.append(candidate)
        else:
            entry = dict(candidate)
            entry["status"] = "suppressed_duplicate"
            entry["duplicate_of"] = duplicate_of.get("region_id")
            suppressed.append(entry)
    return kept, suppressed


def _coverage_ratio(tiles: list[Tile], width: int, height: int, grid: int = 64) -> float:
    """Fraction of the source image covered by the planned tiles.

    ``TilingEngine.plan`` stops at ``max_tiles``, so a tight cap can leave part
    of a very large image unvisited. Reporting coverage keeps that honest
    instead of implying full coverage.
    """
    if width <= 0 or height <= 0 or not tiles:
        return 0.0
    covered = 0
    for gy in range(grid):
        y0 = gy * height / grid
        y1 = (gy + 1) * height / grid
        for gx in range(grid):
            x0 = gx * width / grid
            x1 = (gx + 1) * width / grid
            for tile in tiles:
                if (
                    tile.origin_x < x1
                    and tile.origin_x + tile.width > x0
                    and tile.origin_y < y1
                    and tile.origin_y + tile.height > y0
                ):
                    covered += 1
                    break
    return round(covered / (grid * grid), 4)


def run_tile_inference(
    *,
    source_path: str | Path,
    width: int,
    height: int,
    analyze_tile: AnalyzeTile,
    tile_size: int = 768,
    overlap: int = 96,
    max_tiles: int = 8,
    deadline: float | None = None,
    temp_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Execute a tile plan against one sequential model worker.

    ``deadline`` is a ``time.monotonic()`` instant. When it has passed, tiles
    that have not started are recorded as ``skipped`` and everything already
    completed is preserved.
    """
    started = time.perf_counter()
    engine = TilingEngine(tile_size=tile_size, overlap=overlap, max_tiles=max_tiles)
    tiles = engine.plan(width, height)

    result: dict[str, Any] = {
        "status": "not_executed",
        "executed": False,
        "tile_count": len(tiles),
        "max_tiles": max_tiles,
        "tile_size": tile_size,
        "overlap": overlap,
        "source_dimensions": {"width": width, "height": height},
        "coverage_ratio": _coverage_ratio(tiles, width, height),
        "tiles": [],
        "regions": [],
        "claims": [],
        "summaries": [],
        "suppressed_duplicates": 0,
        "cleanup": {"created": 0, "removed": 0},
        "timing_ms": {},
    }

    # A single tile that already covers the whole image means tiling adds no
    # resolution: the caller's ordinary whole-image inference is strictly
    # better and cheaper, so do not execute a redundant worker pass.
    if len(tiles) == 1:
        only = tiles[0]
        result["tiles"] = [
            {
                **only.to_dict(),
                "status": "skipped",
                "reason": "image fits in a single tile; whole-image inference used",
                "summary": None,
                "error": None,
                "region_count": 0,
                "timing_ms": 0.0,
            }
        ]
        result["status"] = "single_tile"
        result["timing_ms"] = {
            "total_ms": round((time.perf_counter() - started) * 1000, 1),
            "planning_ms": round((time.perf_counter() - started) * 1000, 1),
            "inference_ms": 0.0,
        }
        return result

    from PIL import Image

    owned_temp: tempfile.TemporaryDirectory[str] | None = None
    if temp_dir is None:
        owned_temp = tempfile.TemporaryDirectory(prefix="uvie_tiles_")
        work_dir = Path(owned_temp.name)
    else:
        work_dir = Path(temp_dir)
        work_dir.mkdir(parents=True, exist_ok=True)

    all_regions: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    summaries: list[str] = []
    created = 0
    removed = 0
    inference_ms = 0.0

    try:
        with Image.open(source_path) as source_image:
            for tile in tiles:
                tile_entry: dict[str, Any] = {
                    **tile.to_dict(),
                    "status": "failed",
                    "reason": None,
                    "summary": None,
                    "error": None,
                    "region_count": 0,
                    "timing_ms": 0.0,
                }

                if deadline is not None and time.monotonic() > deadline:
                    tile_entry["status"] = "skipped"
                    tile_entry["reason"] = "document deadline exceeded before tile started"
                    result["tiles"].append(tile_entry)
                    continue

                tile_start = time.perf_counter()
                crop_path = work_dir / f"tile_{tile.tile_id}.png"
                try:
                    # Bound memory: one crop at a time, released immediately.
                    crop = source_image.crop(
                        (
                            tile.origin_x,
                            tile.origin_y,
                            tile.origin_x + tile.width,
                            tile.origin_y + tile.height,
                        )
                    )
                    try:
                        crop.save(str(crop_path), format="PNG")
                        created += 1
                        summary, tile_regions = analyze_tile(crop_path, tile)
                    finally:
                        crop.close()

                    tile_entry["status"] = "succeeded"
                    tile_entry["summary"] = summary
                    if summary:
                        summaries.append(summary)
                        claims.append(
                            {
                                "statement": summary,
                                "source": "tile_vlm",
                                "status": "model_inferred",
                                "tile_id": tile.tile_id,
                                "tile_box": [
                                    tile.origin_x,
                                    tile.origin_y,
                                    tile.origin_x + tile.width,
                                    tile.origin_y + tile.height,
                                ],
                                "provenance": {
                                    "channel": "tile_vlm",
                                    "tile_id": tile.tile_id,
                                    "coordinate_space": "source_pixel",
                                },
                            }
                        )

                    mapped: list[dict[str, Any]] = []
                    for index, region in enumerate(tile_regions):
                        box = region.get("box")
                        if not box:
                            continue
                        mapped_box = TilingEngine.map_box(tile, box)
                        mapped.append(
                            {
                                "region_id": f"t{tile.tile_id}-r{index}",
                                "region_type": str(region.get("region_type", "region")),
                                "box": mapped_box,
                                "area": region.get("area"),
                                "tile_id": tile.tile_id,
                                "tile_box": [
                                    tile.origin_x,
                                    tile.origin_y,
                                    tile.origin_x + tile.width,
                                    tile.origin_y + tile.height,
                                ],
                                "source": "cv",
                                "method": "opencv_contours",
                                "status": "measured",
                                "provenance": {
                                    "channel": "tile_layout",
                                    "tile_id": tile.tile_id,
                                    "tile_local_box": [int(v) for v in box[:4]],
                                    "coordinate_space": "source_pixel",
                                },
                            }
                        )
                    all_regions.extend(mapped)
                    tile_entry["region_count"] = len(mapped)
                except Exception as exc:  # noqa: BLE001 - one tile must not kill the run
                    tile_entry["status"] = "failed"
                    tile_entry["error"] = str(exc)
                finally:
                    tile_elapsed_ms = (time.perf_counter() - tile_start) * 1000
                    inference_ms += tile_elapsed_ms
                    tile_entry["timing_ms"] = round(tile_elapsed_ms, 1)
                    try:
                        if crop_path.exists():
                            crop_path.unlink()
                            removed += 1
                    except OSError:
                        pass
                result["tiles"].append(tile_entry)
    finally:
        if owned_temp is not None:
            owned_temp.cleanup()

    kept, suppressed = suppress_duplicate_regions(all_regions)
    succeeded = [t["tile_id"] for t in result["tiles"] if t["status"] == "succeeded"]
    failed = [t["tile_id"] for t in result["tiles"] if t["status"] == "failed"]
    skipped = [t["tile_id"] for t in result["tiles"] if t["status"] == "skipped"]

    if succeeded and not failed and not skipped:
        status = "completed"
    elif succeeded:
        status = "partial"
    else:
        status = "failed"

    result["status"] = status
    result["executed"] = True
    result["tiles_succeeded"] = succeeded
    result["tiles_failed"] = failed
    result["tiles_skipped"] = skipped
    result["regions"] = kept
    result["claims"] = claims
    result["summaries"] = summaries
    result["suppressed_duplicates"] = len(suppressed)
    result["suppressed_region_ids"] = [r.get("region_id") for r in suppressed]
    result["cleanup"] = {"created": created, "removed": removed}
    result["timing_ms"] = {
        "total_ms": round((time.perf_counter() - started) * 1000, 1),
        "planning_ms": 0.0,
        "inference_ms": round(inference_ms, 1),
    }
    return result
