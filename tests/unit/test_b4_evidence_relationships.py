"""B4 Evidence Relationship Model tests."""

from __future__ import annotations

from uvie.domain.enums import EvidenceRelationType
from uvie.domain.perception import EvidenceRelation
from uvie.domain.perception_graph import GraphEdge, GraphNode, PerceptionGraph

# ---- EvidenceRelationType ----


def test_relation_type_has_six_values() -> None:
    expected = {"supports", "contradicts", "derived_from", "corroborates", "located_in", "same_as"}
    actual = {r.value for r in EvidenceRelationType}
    assert actual == expected


def test_relation_type_is_str_enum() -> None:
    assert EvidenceRelationType.SUPPORTS == "supports"
    assert isinstance(EvidenceRelationType.SUPPORTS, str)


# ---- EvidenceRelation ----


def test_evidence_relation_defaults() -> None:
    er = EvidenceRelation()
    assert er.source_id == ""
    assert er.target_id == ""
    assert er.relation_type == EvidenceRelationType.SUPPORTS
    assert er.confidence is None
    assert er.attributes == {}


def test_evidence_relation_construction() -> None:
    er = EvidenceRelation(
        source_id="src-1",
        target_id="tgt-1",
        relation_type=EvidenceRelationType.CONTRADICTS,
        confidence=0.8,
        attributes={"reason": "count mismatch"},
    )
    assert er.source_id == "src-1"
    assert er.target_id == "tgt-1"
    assert er.relation_type == EvidenceRelationType.CONTRADICTS
    assert er.confidence == 0.8


def test_evidence_relation_frozen() -> None:
    er = EvidenceRelation(source_id="a", target_id="b")
    try:
        er.source_id = "c"  # type: ignore[misc]
        raise AssertionError()
    except (AttributeError, TypeError):
        pass


# ---- GraphEdge typed relation ----


def test_graph_edge_str_relation() -> None:
    edge = GraphEdge(source="a", target="b", relation="contains")
    assert edge.relation == "contains"


def test_graph_edge_typed_relation() -> None:
    edge = GraphEdge(source="a", target="b", relation=EvidenceRelationType.SUPPORTS)
    assert edge.relation == EvidenceRelationType.SUPPORTS
    assert edge.relation == "supports"


def test_graph_edge_default_relation() -> None:
    edge = GraphEdge()
    assert edge.relation == ""


# ---- Directionality ----


def test_supports_direction() -> None:
    # Source supports target
    edge = GraphEdge(source="ocr", target="vlm_claim", relation=EvidenceRelationType.SUPPORTS)
    assert edge.source == "ocr"
    assert edge.target == "vlm_claim"


def test_contradicts_direction() -> None:
    edge = GraphEdge(source="cv", target="vlm_claim", relation=EvidenceRelationType.CONTRADICTS)
    assert edge.source == "cv"
    assert edge.target == "vlm_claim"


def test_derived_from_direction() -> None:
    # Source derived from target
    edge = GraphEdge(source="claim", target="ocr_text", relation=EvidenceRelationType.DERIVED_FROM)
    assert edge.source == "claim"
    assert edge.target == "ocr_text"


def test_located_in_direction() -> None:
    edge = GraphEdge(source="text_block", target="region", relation=EvidenceRelationType.LOCATED_IN)
    assert edge.source == "text_block"
    assert edge.target == "region"


def test_same_as_direction() -> None:
    edge = GraphEdge(source="region_a", target="region_b", relation=EvidenceRelationType.SAME_AS)
    assert edge.source == "region_a"
    assert edge.target == "region_b"


# ---- Serialization ----


def test_graph_edge_to_dict_relation() -> None:
    edge = GraphEdge(source="a", target="b", relation=EvidenceRelationType.SUPPORTS)
    d = edge.__dataclass_fields__
    assert "relation" in d


def test_perception_graph_to_dict() -> None:
    graph = PerceptionGraph()
    node = GraphNode(node_id="n1", node_type="region")
    graph.nodes.append(node)
    edge = GraphEdge(source="n1", target="n2", relation=EvidenceRelationType.SUPPORTS)
    graph.edges.append(edge)
    d = graph.to_dict()
    assert d["edges"][0]["relation"] == "supports"


# ---- Unknown relationship handling ----


def test_unknown_relation_string_preserved() -> None:
    edge = GraphEdge(source="a", target="b", relation="custom_relation")
    assert edge.relation == "custom_relation"


# ---- Missing identifiers ----


def test_evidence_relation_empty_ids() -> None:
    er = EvidenceRelation()
    assert er.source_id == ""
    assert er.target_id == ""


# ---- Phase A/B1/B2/B3 regression ----


def test_b4_phase_a_status() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8


def test_b4_b1_str_id() -> None:
    from uvie.domain.models import Finding

    f = Finding()
    assert isinstance(f.str_id, str)


def test_b4_b2_provenance_record() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    pr = ProvenanceRecord(engine="test", method="test")
    assert pr.engine == "test"


def test_b4_b3_conversion_result() -> None:
    from uvie.domain.perception import ConversionResult

    cr = ConversionResult(success=True, source_type="A", destination_type="B")
    assert cr.success is True
