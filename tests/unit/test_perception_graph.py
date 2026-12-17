from uvie.domain.perception import BBox, PerceptionResult, Region, TextBlock
from uvie.domain.perception_graph import build_perception_graph


def test_graph_from_empty_result() -> None:
    result = PerceptionResult()
    graph = build_perception_graph(result)
    data = graph.to_dict()
    assert len(data["nodes"]) == 1  # page node
    assert data["nodes"][0]["node_type"] == "page"
    assert data["edges"] == []


def test_graph_with_regions_and_text() -> None:
    result = PerceptionResult()
    result.regions.append(Region(region_id="r1", bbox=BBox(0, 0, 10, 10)))
    result.regions.append(Region(region_id="r2", bbox=BBox(20, 20, 30, 30)))
    result.text_blocks.append(TextBlock(block_id="t1", text="hi", bbox=BBox(2, 2, 8, 8)))
    graph = build_perception_graph(result)
    data = graph.to_dict()
    node_types = [n["node_type"] for n in data["nodes"]]
    assert "page" in node_types
    assert node_types.count("region") == 2
    assert node_types.count("text_block") == 1
    # page contains 2 regions + 1 text
    contains_edges = [e for e in data["edges"] if e["relation"] == "contains"]
    assert len(contains_edges) >= 3
    # text block inside region r1 -> contains edge region->text
    region_text_edges = [
        e
        for e in data["edges"]
        if e["relation"] == "contains" and e["source"].startswith("region-")
    ]
    assert len(region_text_edges) == 1


def test_graph_overlap_edge() -> None:
    result = PerceptionResult()
    result.regions.append(Region(region_id="a", bbox=BBox(0, 0, 10, 10)))
    result.regions.append(Region(region_id="b", bbox=BBox(5, 5, 15, 15)))
    graph = build_perception_graph(result)
    data = graph.to_dict()
    overlaps = [e for e in data["edges"] if e["relation"] == "overlaps"]
    assert len(overlaps) == 1
