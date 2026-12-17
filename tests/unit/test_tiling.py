from uvie.media.tiling import Tile, TilingEngine


def test_single_tile_for_small_image() -> None:
    engine = TilingEngine(tile_size=100, overlap=10, max_tiles=4)
    tiles = engine.plan(80, 60)
    assert len(tiles) == 1
    assert tiles[0].origin_x == 0
    assert tiles[0].origin_y == 0
    assert tiles[0].width == 80
    assert tiles[0].height == 60


def test_tiles_cover_large_image() -> None:
    engine = TilingEngine(tile_size=100, overlap=10, max_tiles=16)
    tiles = engine.plan(250, 200)
    assert len(tiles) > 1
    # Every pixel column/row should be covered by at least one tile.
    xs = set()
    ys = set()
    for t in tiles:
        for x in range(t.origin_x, t.origin_x + t.width):
            xs.add(x)
        for y in range(t.origin_y, t.origin_y + t.height):
            ys.add(y)
    assert len(xs) == 250
    assert len(ys) == 200


def test_max_tiles_cap() -> None:
    engine = TilingEngine(tile_size=50, overlap=5, max_tiles=3)
    tiles = engine.plan(300, 300)
    assert len(tiles) <= 3


def test_map_box() -> None:
    tile = Tile(0, 100, 200, 50, 50)
    mapped = TilingEngine.map_box(tile, (5, 5, 15, 15))
    assert mapped == [105, 205, 115, 215]


def test_invalid_params() -> None:
    try:
        TilingEngine(tile_size=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    try:
        TilingEngine(tile_size=10, overlap=10)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    try:
        TilingEngine(tile_size=10, max_tiles=0)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
