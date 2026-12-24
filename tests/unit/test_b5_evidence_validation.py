"""B5 Evidence Validation tests."""

from __future__ import annotations

from uvie.domain.enums import ValidationSeverity
from uvie.domain.models import Evidence, Finding
from uvie.domain.perception import (
    EvidenceValidator,
    Region,
    ValidationResult,
    ValidationViolation,
)
from uvie.domain.perception_graph import GraphEdge, GraphNode, PerceptionGraph

# ---- ValidationViolation and ValidationResult ----


def test_validation_violation_defaults() -> None:
    v = ValidationViolation(rule_id="TEST-001", severity=ValidationSeverity.WARNING, message="test")
    assert v.rule_id == "TEST-001"
    assert v.severity == ValidationSeverity.WARNING
    assert v.field == ""
    assert v.recommendation == ""


def test_validation_result_defaults() -> None:
    r = ValidationResult(evidence_id="e1")
    assert r.evidence_id == "e1"
    assert r.violations == []
    assert r.is_valid is True
    assert r.is_eligible is True


# ---- Valid evidence ----


def test_valid_finding() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", source_type="cv")
    r = v.validate(f)
    assert r.is_valid is True
    assert r.is_eligible is True


def test_valid_evidence() -> None:
    v = EvidenceValidator()
    e = Evidence(method="opencv")
    r = v.validate(e)
    assert r.is_valid is True


# ---- Missing identifiers ----


def test_missing_identifier() -> None:
    v = EvidenceValidator()

    # Create an object with no id attributes
    class NoId:
        pass

    r = v.validate(NoId())
    assert r.is_valid is False
    assert any(vv.rule_id == "EID-001" for vv in r.violations)


# ---- Invalid source ----


def test_unknown_source_warning() -> None:
    v = EvidenceValidator()
    f = Finding(source_type="totally_unknown", description="test")  # type: ignore[arg-type]
    r = v.validate(f)
    # Should be valid (warning, not error) but has warning
    assert any(vv.rule_id == "SRC-002" for vv in r.violations)
    assert any(vv.severity == ValidationSeverity.WARNING for vv in r.violations)


def test_missing_source_error() -> None:
    v = EvidenceValidator()

    # Object with no source attribute
    class NoSource:
        str_id = "test-id"

    r = v.validate(NoSource())
    assert r.is_valid is False
    assert any(vv.rule_id == "SRC-001" for vv in r.violations)


# ---- Confidence boundaries ----


def test_confidence_out_of_range() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=1.5)
    r = v.validate(f)
    assert r.is_valid is False
    assert any(vv.rule_id == "CONF-001" for vv in r.violations)


def test_confidence_negative() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=-0.5)
    r = v.validate(f)
    assert r.is_valid is False


def test_confidence_nan() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=float("nan"))
    r = v.validate(f)
    assert r.is_valid is False


def test_confidence_non_numeric() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence="high")  # type: ignore[arg-type]
    r = v.validate(f)
    assert r.is_valid is False
    assert any(vv.rule_id == "CONF-001" for vv in r.violations)


def test_confidence_one_warning_for_vlm() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", source_type="vlm", confidence=1.0)  # type: ignore[arg-type]
    r = v.validate(f)
    assert r.is_valid is True  # warning, not error
    assert any(vv.rule_id == "CONF-002" for vv in r.violations)


def test_confidence_none_ok() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=None)
    r = v.validate(f)
    assert r.is_valid is True


# ---- Coordinate / geometry ----


def test_invalid_bbox_min_gt_max() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import BBox

    region = Region(region_id="r1", bbox=BBox(x_min=5, y_min=5, x_max=3, y_max=3))
    r = v.validate(region)
    assert r.is_valid is False
    assert any(vv.rule_id == "COORD-001" for vv in r.violations)


def test_negative_coordinates_warning() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import BBox

    region = Region(region_id="r1", bbox=BBox(x_min=-1, y_min=-1, x_max=5, y_max=5))
    r = v.validate(region)
    assert r.is_valid is True  # warning, not error
    assert any(
        vv.rule_id == "COORD-001" and vv.severity == ValidationSeverity.WARNING
        for vv in r.violations
    )


def test_valid_bbox() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import BBox

    region = Region(region_id="r1", bbox=BBox(x_min=0, y_min=0, x_max=10, y_max=10))
    r = v.validate(region)
    assert r.is_valid is True


# ---- Provenance ----


def test_invalid_timestamp() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import Provenance

    Provenance(engine="test", method="test", timestamp="not-a-date")  # type: ignore[arg-type]

    # Provenance.timestamp is datetime, but we pass str for testing
    # Actually Provenance.timestamp is datetime, so this won't work. Test with EvidenceEnvelope instead.
    # Let's test with a mock object
    class MockProv:
        timestamp = "not-a-date"

    class MockEvidence:
        str_id = "e1"
        source = "cv"
        confidence = None
        bbox = None
        parent_evidence_ids = []
        schema_version = "2.0"
        provenance = MockProv()

    r = v.validate(MockEvidence())
    assert any(vv.rule_id == "TS-001" for vv in r.violations)


# ---- Parent references ----


def test_self_parent_error() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", parent_evidence_ids=["f1"])
    f = Finding(finding_id=__import__("uuid").uuid4(), description="test")
    # Manually set parent to self
    import dataclasses

    f2 = dataclasses.replace(f, parent_evidence_ids=[str(f.finding_id)])
    r = v.validate(f2)
    assert r.is_valid is False
    assert any(vv.rule_id == "EID-004" for vv in r.violations)


def test_duplicate_parent_warning() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", parent_evidence_ids=["p1", "p1"])
    r = v.validate(f)
    assert r.is_valid is True  # warning, not error
    assert any(vv.rule_id == "EID-005" for vv in r.violations)


# ---- Schema version ----


def test_unsupported_schema_version() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import PerceptionResult

    pr = PerceptionResult(schema_version="99.0")
    r = v.validate(pr)
    assert any(vv.rule_id == "SCHEMA-001" for vv in r.violations)


def test_supported_schema_version() -> None:
    v = EvidenceValidator()
    from uvie.domain.perception import PerceptionResult

    pr = PerceptionResult(schema_version="2.0")
    r = v.validate(pr)
    assert not any(vv.rule_id == "SCHEMA-001" for vv in r.violations)


# ---- Collection validation ----


def test_validate_collection() -> None:
    v = EvidenceValidator()
    f1 = Finding(description="a", finding_id=__import__("uuid").uuid4())
    f2 = Finding(description="b", finding_id=__import__("uuid").uuid4())
    results = v.validate_collection([f1, f2])
    assert len(results) == 2
    assert all(r.is_valid for r in results)


def test_validate_collection_duplicate_ids() -> None:
    v = EvidenceValidator()
    uid = __import__("uuid").uuid4()
    f1 = Finding(description="a", finding_id=uid)
    f2 = Finding(description="b", finding_id=uid)
    results = v.validate_collection([f1, f2])
    assert any(not r.is_valid for r in results)
    assert any(vv.rule_id == "EID-002" for r in results for vv in r.violations)


# ---- Non-mutation ----


def test_validate_does_not_mutate() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=0.5)
    original_conf = f.confidence
    v.validate(f)
    assert f.confidence == original_conf


# ---- Determinism ----


def test_validate_deterministic() -> None:
    v = EvidenceValidator()
    f = Finding(description="test", confidence=0.5)
    r1 = v.validate(f)
    r2 = v.validate(f)
    assert r1.is_valid == r2.is_valid
    assert len(r1.violations) == len(r2.violations)


# ---- Graph validation ----


def test_validate_graph_missing_node() -> None:
    v = EvidenceValidator()
    graph = PerceptionGraph()
    node = GraphNode(node_id="n1", node_type="region")
    graph.nodes.append(node)
    edge = GraphEdge(source="n1", target="n2", relation="supports")
    graph.edges.append(edge)
    violations = v.validate_graph(graph)
    assert any(vv.rule_id == "REL-001" for vv in violations)


def test_validate_graph_valid() -> None:
    v = EvidenceValidator()
    graph = PerceptionGraph()
    n1 = GraphNode(node_id="n1", node_type="region")
    n2 = GraphNode(node_id="n2", node_type="region")
    graph.nodes.append(n1)
    graph.nodes.append(n2)
    edge = GraphEdge(source="n1", target="n2", relation="supports")
    graph.edges.append(edge)
    violations = v.validate_graph(graph)
    assert len(violations) == 0


def test_validate_graph_unknown_relation() -> None:
    v = EvidenceValidator()
    graph = PerceptionGraph()
    n1 = GraphNode(node_id="n1", node_type="region")
    n2 = GraphNode(node_id="n2", node_type="region")
    graph.nodes.append(n1)
    graph.nodes.append(n2)
    edge = GraphEdge(source="n1", target="n2", relation="totally_unknown_relation")
    graph.edges.append(edge)
    violations = v.validate_graph(graph)
    assert any(vv.rule_id == "REL-002" for vv in violations)


def test_validate_graph_derived_from_cycle() -> None:
    v = EvidenceValidator()
    graph = PerceptionGraph()
    n1 = GraphNode(node_id="n1", node_type="region")
    n2 = GraphNode(node_id="n2", node_type="region")
    graph.nodes.append(n1)
    graph.nodes.append(n2)
    e1 = GraphEdge(source="n1", target="n2", relation="derived_from")
    e2 = GraphEdge(source="n2", target="n1", relation="derived_from")
    graph.edges.append(e1)
    graph.edges.append(e2)
    violations = v.validate_graph(graph)
    assert any(vv.rule_id == "REL-004" for vv in violations)


def test_validate_graph_same_as_self_link() -> None:
    v = EvidenceValidator()
    graph = PerceptionGraph()
    n1 = GraphNode(node_id="n1", node_type="region")
    graph.nodes.append(n1)
    edge = GraphEdge(source="n1", target="n1", relation="same_as")
    graph.edges.append(edge)
    violations = v.validate_graph(graph)
    assert any(vv.rule_id == "REL-003" for vv in violations)


# ---- Phase A/B1/B2/B3/B4 regression ----


def test_b5_phase_a_status() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8


def test_b5_b1_str_id() -> None:
    from uvie.domain.models import Finding

    f = Finding()
    assert isinstance(f.str_id, str)


def test_b5_b2_provenance_record() -> None:
    from uvie.domain.evidence_envelope import ProvenanceRecord

    pr = ProvenanceRecord(engine="test", method="test")
    assert pr.engine == "test"


def test_b5_b3_conversion_result() -> None:
    from uvie.domain.perception import ConversionResult

    cr = ConversionResult(success=True, source_type="A", destination_type="B")
    assert cr.success is True


def test_b5_b4_relation_type() -> None:
    from uvie.domain.enums import EvidenceRelationType

    assert len(EvidenceRelationType) == 6
