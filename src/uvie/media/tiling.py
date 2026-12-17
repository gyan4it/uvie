"""Optional overlapping tiling for large images.

Provides deterministic tile planning and coordinate mapping back to the
original image space. Tiling is opt-in; small images use a single tile.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tile:
    tile_id: int
    origin_x: int
    origin_y: int
    width: int
    height: int

    def to_dict(self) -> dict[str, int]:
        return {
            "tile_id": self.tile_id,
            "origin_x": self.origin_x,
            "origin_y": self.origin_y,
            "width": self.width,
            "height": self.height,
        }


class TilingEngine:
    """Plan overlapping tiles for an image."""

    def __init__(self, tile_size: int = 768, overlap: int = 96, max_tiles: int = 8) -> None:
        if tile_size <= 0:
            raise ValueError("tile_size must be positive")
        if overlap < 0 or overlap >= tile_size:
            raise ValueError("overlap must be in [0, tile_size)")
        if max_tiles <= 0:
            raise ValueError("max_tiles must be positive")
        self.tile_size = tile_size
        self.overlap = overlap
        self.max_tiles = max_tiles

    def plan(self, width: int, height: int) -> list[Tile]:
        """Return a list of tiles covering the image."""
        if width <= 0 or height <= 0:
            raise ValueError("image dimensions must be positive")

        # Small images: single tile.
        if width <= self.tile_size and height <= self.tile_size:
            return [Tile(0, 0, 0, width, height)]

        x_starts = self._starts(width)
        y_starts = self._starts(height)

        tiles: list[Tile] = []
        for y in y_starts:
            for x in x_starts:
                tw = min(self.tile_size, width - x)
                th = min(self.tile_size, height - y)
                tiles.append(Tile(len(tiles), x, y, tw, th))
                if len(tiles) >= self.max_tiles:
                    return tiles
        return tiles

    def _starts(self, dimension: int) -> list[int]:
        if dimension <= self.tile_size:
            return [0]
        step = self.tile_size - self.overlap
        starts = list(range(0, dimension - self.tile_size + 1, step))
        # Ensure the last tile reaches the edge.
        last = dimension - self.tile_size
        if starts[-1] != last:
            starts.append(last)
        return starts

    @staticmethod
    def map_box(tile: Tile, box: list[int] | tuple[int, int, int, int]) -> list[int]:
        """Map a box from tile-local coordinates to original coordinates."""
        x0, y0, x1, y1 = (int(v) for v in box)
        return [
            x0 + tile.origin_x,
            y0 + tile.origin_y,
            x1 + tile.origin_x,
            y1 + tile.origin_y,
        ]
