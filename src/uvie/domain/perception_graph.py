"""Lightweight perception graph (Phase 12).

A structured JSON representation of detected entities and their
geometric relationships. No heavyweight graph database is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from .perception import PerceptionResult


@dataclass(frozen=True)
class GraphNode:
    node_id: str = field(default_factory=lambda: str(uuid4()))
    node_type: str = ""
    ref_id: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)
    evidence_refs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class GraphEdge:
    edge_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = ""
    target: str = ""
    relation: str = ""
    status: str = "measured"  # measured | inferred
    confidence: float | None = None


@dataclass
class PerceptionGraph:
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [
                {
                    "node_id": n.node_id,
                    "node_type": n.node_type,
                    "ref_id": n.ref_id,
                    "attributes": n.attributes,
                    "evidence_refs": n.evidence_refs,
                }
                for n in self.nodes
            ],
            "edges": [
                {
                    "edge_id": e.edge_id,
                    "source": e.source,
                    "target": e.target,
                    "relation": e.relation,
                    "status": e.status,
                    "confidence": e.confidence,
                }
                for e in self.edges
            ],
        }


def _bbox_tuple(bbox: Any) -> tuple[float, float, float, float] | None:
    if bbox is None:
        return None
    if hasattr(bbox, "x_min"):
        return (bbox.x_min, bbox.y_min, bbox.x_max, bbox.y_max)
    if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
        return (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    return None


def build_perception_graph(result: PerceptionResult) -> PerceptionGraph:
    graph = PerceptionGraph()

    page_id = f"page-{result.page.page_number}"
    graph.nodes.append(
        GraphNode(
            node_id=page_id,
            node_type="page",
            ref_id=None,
            attributes={"page_number": result.page.page_number},
        )
    )

    region_ids: list[str] = []
    for region in result.regions:
        rid = f"region-{region.region_id}"
        region_ids.append(rid)
        graph.nodes.append(
            GraphNode(
                node_id=rid,
                node_type="region",
                ref_id=region.region_id,
                attributes={"area": region.area, "source": region.source},
            )
        )
        graph.edges.append(
            GraphEdge(source=page_id, target=rid, relation="contains", status="measured")
        )

    text_ids: list[str] = []
    for tb in result.text_blocks:
        tid = f"text-{tb.block_id}"
        text_ids.append(tid)
        graph.nodes.append(
            GraphNode(
                node_id=tid,
                node_type="text_block",
                ref_id=tb.block_id,
                attributes={"text": tb.text[:120]},
            )
        )
        graph.edges.append(
            GraphEdge(source=page_id, target=tid, relation="contains", status="measured")
        )

    # Geometry-based region relationships.
    region_boxes = []
    for rid, region in zip(region_ids, result.regions, strict=False):
        b = _bbox_tuple(region.bbox)
        if b:
            region_boxes.append((rid, b))

    for i in range(len(region_boxes)):
        for j in range(i + 1, len(region_boxes)):
            a_id, a = region_boxes[i]
            b_id, b = region_boxes[j]
            # overlap
            ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
            iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
            if ix > 0 and iy > 0:
                graph.edges.append(
                    GraphEdge(source=a_id, target=b_id, relation="overlaps", status="measured")
                )
            # above/below
            if a[3] <= b[1]:
                graph.edges.append(
                    GraphEdge(source=a_id, target=b_id, relation="above", status="measured")
                )
            elif b[3] <= a[1]:
                graph.edges.append(
                    GraphEdge(source=b_id, target=a_id, relation="above", status="measured")
                )
            # left/right
            if a[2] <= b[0]:
                graph.edges.append(
                    GraphEdge(source=a_id, target=b_id, relation="left_of", status="measured")
                )
            elif b[2] <= a[0]:
                graph.edges.append(
                    GraphEdge(source=b_id, target=a_id, relation="left_of", status="measured")
                )
            # aligned (within tolerance)
            if abs(a[0] - b[0]) <= 4:
                graph.edges.append(
                    GraphEdge(source=a_id, target=b_id, relation="aligned_left", status="measured")
                )
            if abs(a[1] - b[1]) <= 4:
                graph.edges.append(
                    GraphEdge(source=a_id, target=b_id, relation="aligned_top", status="measured")
                )

    # Text blocks near regions (contains-ish): if a text block bbox is inside a region bbox.
    for tid, tb in zip(text_ids, result.text_blocks, strict=False):
        tb_box = _bbox_tuple(tb.bbox)
        if not tb_box:
            continue
        for rid, rb in region_boxes:
            if (
                rb[0] <= tb_box[0]
                and rb[1] <= tb_box[1]
                and tb_box[2] <= rb[2]
                and tb_box[3] <= rb[3]
            ):
                graph.edges.append(
                    GraphEdge(source=rid, target=tid, relation="contains", status="measured")
                )

    return graph
