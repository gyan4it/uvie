"""Lightweight perception graph (Phase 12).

A structured JSON representation of detected entities and their
geometric relationships. No heavyweight graph database is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from .enums import EvidenceRelationType
from .perception import EvidenceRelation, PerceptionResult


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
    relation: str | EvidenceRelationType = ""
    status: str = "measured"  # measured | inferred
    confidence: float | None = None


@dataclass
class PerceptionGraph:
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)
    # Additive typed relationships (Phase B/C1.6). Legacy string edges remain
    # for backward compatibility; these are the typed, validated form.
    typed_relationships: list[EvidenceRelation] = field(default_factory=list)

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
            "typed_relationships": [
                {
                    "relation_id": r.relation_id,
                    "source_id": r.source_id,
                    "target_id": r.target_id,
                    "relation_type": r.relation_type,
                    "confidence": r.confidence,
                    "attributes": r.attributes,
                }
                for r in self.typed_relationships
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

    graph.typed_relationships = build_typed_relationships(result)
    return graph


def _add_unique_relationship(
    relationships: list[EvidenceRelation], relation: EvidenceRelation
) -> None:
    if relation.source_id == "" or relation.target_id == "":
        return
    if (
        relation.source_id == relation.target_id
        and relation.relation_type != EvidenceRelationType.SAME_AS
    ):
        return
    for existing in relationships:
        if (
            existing.source_id == relation.source_id
            and existing.target_id == relation.target_id
            and existing.relation_type == relation.relation_type
        ):
            return
    relationships.append(relation)


def build_typed_relationships(result: PerceptionResult) -> list[EvidenceRelation]:
    """Construct conservative typed relationships from a perception result.

    Only relationships that are directly supported by the available typed fields
    are created. Legacy string relations that have no typed equivalent are left
    in ``GraphEdge`` and are not converted into an unsupported typed claim.
    """
    relationships: list[EvidenceRelation] = []

    page_id = f"page-{result.page.page_number}"
    region_ids = [f"region-{region.region_id}" for region in result.regions]
    text_ids = [f"text-{block.block_id}" for block in result.text_blocks]

    # Regions and text blocks are located in their page.
    for region_id in region_ids:
        _add_unique_relationship(
            relationships,
            EvidenceRelation(
                source_id=region_id,
                target_id=page_id,
                relation_type=EvidenceRelationType.LOCATED_IN,
                confidence=None,
                attributes={"source": "perception_graph"},
            ),
        )
    for text_id in text_ids:
        _add_unique_relationship(
            relationships,
            EvidenceRelation(
                source_id=text_id,
                target_id=page_id,
                relation_type=EvidenceRelationType.LOCATED_IN,
                confidence=None,
                attributes={"source": "perception_graph"},
            ),
        )

    # Text blocks contained in a region are located in that region.
    for text_id, text_block in zip(text_ids, result.text_blocks, strict=False):
        text_box = _bbox_tuple(text_block.bbox)
        if text_box is None:
            continue
        for region_id, region in zip(region_ids, result.regions, strict=False):
            region_box = _bbox_tuple(region.bbox)
            if region_box is None:
                continue
            if (
                region_box[0] <= text_box[0]
                and region_box[1] <= text_box[1]
                and text_box[2] <= region_box[2]
                and text_box[3] <= region_box[3]
            ):
                _add_unique_relationship(
                    relationships,
                    EvidenceRelation(
                        source_id=text_id,
                        target_id=region_id,
                        relation_type=EvidenceRelationType.LOCATED_IN,
                        confidence=region.confidence,
                        attributes={"source": "containment"},
                    ),
                )

    # Identical region boxes are same_as (geometric duplicate detection).
    for i in range(len(region_ids)):
        for j in range(i + 1, len(region_ids)):
            left_box = _bbox_tuple(result.regions[i].bbox)
            right_box = _bbox_tuple(result.regions[j].bbox)
            if left_box is not None and left_box == right_box:
                _add_unique_relationship(
                    relationships,
                    EvidenceRelation(
                        source_id=region_ids[i],
                        target_id=region_ids[j],
                        relation_type=EvidenceRelationType.SAME_AS,
                        confidence=None,
                        attributes={"source": "identical_bbox"},
                    ),
                )

    # Claims that are supported by OCR text are supports relations.
    claim_ids = [f"claim-{claim.claim_id}" for claim in result.claims]
    for claim_id, claim in zip(claim_ids, result.claims, strict=False):
        for text_id, text_block in zip(text_ids, result.text_blocks, strict=False):
            if claim.statement and claim.statement.lower() in str(text_block.text).lower():
                _add_unique_relationship(
                    relationships,
                    EvidenceRelation(
                        source_id=text_id,
                        target_id=claim_id,
                        relation_type=EvidenceRelationType.SUPPORTS,
                        confidence=claim.confidence,
                        attributes={"source": "ocr_text_match"},
                    ),
                )

    # Claims with evidence_refs are derived from those references.
    for claim_id, claim in zip(claim_ids, result.claims, strict=False):
        for ref in claim.evidence_refs:
            _add_unique_relationship(
                relationships,
                EvidenceRelation(
                    source_id=claim_id,
                    target_id=str(ref),
                    relation_type=EvidenceRelationType.DERIVED_FROM,
                    confidence=claim.confidence,
                    attributes={"source": "evidence_ref"},
                ),
            )

    return relationships


# Backward-compatible aliases for callers/tests that use alternate names.
construct_typed_relationships = build_typed_relationships
build_evidence_relations = build_typed_relationships
