"""B1 Evidence Identity tests."""

from __future__ import annotations

from uuid import uuid4

from uvie.application.cache import CacheManager
from uvie.application.perception_adapter import (
    claim_to_finding,
    finding_to_claim,
)
from uvie.domain.models import Evidence, Finding
from uvie.domain.perception import (
    Claim,
    Measurement,
    Region,
    TextBlock,
)

# ---- Identity: str_id ----


def test_finding_str_id() -> None:
    f = Finding()
    assert f.str_id == str(f.finding_id)
    assert isinstance(f.str_id, str)


def test_evidence_str_id() -> None:
    e = Evidence()
    assert e.str_id == str(e.evidence_id)
    assert isinstance(e.str_id, str)


def test_str_id_stable() -> None:
    f = Finding()
    assert f.str_id == f.str_id


def test_uuid_preserved() -> None:
    uid = uuid4()
    f = Finding(finding_id=uid)
    assert f.finding_id == uid
    assert f.str_id == str(uid)


# ---- Parent-child references ----


def test_finding_parent_default_empty() -> None:
    f = Finding()
    assert f.parent_evidence_ids == []
    assert isinstance(f.parent_evidence_ids, list)


def test_finding_parent_no_shared_mutable() -> None:
    f1 = Finding()
    f2 = Finding()
    f1.parent_evidence_ids.append("x")
    assert f2.parent_evidence_ids == []


def test_finding_parent_multiple() -> None:
    f = Finding(parent_evidence_ids=["a", "b", "c"])
    assert f.parent_evidence_ids == ["a", "b", "c"]


def test_claim_parent_default_empty() -> None:
    c = Claim()
    assert c.parent_evidence_ids == []


def test_region_parent_default_empty() -> None:
    r = Region()
    assert r.parent_evidence_ids == []


def test_textblock_parent_default_empty() -> None:
    t = TextBlock()
    assert t.parent_evidence_ids == []


def test_measurement_parent_default_empty() -> None:
    m = Measurement()
    assert m.parent_evidence_ids == []


def test_evidence_parent_default_empty() -> None:
    e = Evidence()
    assert e.parent_evidence_ids == []


def test_no_self_parent_in_conversion() -> None:
    fid = uuid4()
    f = Finding(finding_id=fid)
    claim = finding_to_claim(f)
    # Claim should not have its own ID as parent
    assert str(fid) not in claim.parent_evidence_ids


# ---- Conversion identity preservation ----


def test_finding_claim_roundtrip_id() -> None:
    fid = uuid4()
    f = Finding(finding_id=fid, description="test")
    claim = finding_to_claim(f)
    assert claim.claim_id == str(fid)
    f2 = claim_to_finding(claim)
    assert f2.finding_id == fid


def test_conversion_preserves_parent_refs() -> None:
    fid = uuid4()
    f = Finding(finding_id=fid, description="test", parent_evidence_ids=["parent1", "parent2"])
    claim = finding_to_claim(f)
    assert claim.parent_evidence_ids == ["parent1", "parent2"]
    f2 = claim_to_finding(claim)
    assert f2.parent_evidence_ids == ["parent1", "parent2"]


# ---- Cache security ----


def test_cache_path_traversal_rejected() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    try:
        cm._path("../../etc/passwd")
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass


def test_cache_path_absolute_rejected() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    try:
        cm._path("/etc/passwd")
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass


def test_cache_path_backslash_rejected() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    try:
        cm._path("..\\..\\windows\\system32")
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass


def test_cache_path_valid_key_works() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    path = cm._path("abcdef1234567890")
    assert path.name == "abcdef1234567890.json"
    assert str(cm.cache_dir) in str(path)


def test_cache_path_null_byte_rejected() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    try:
        cm._path("key\x00.json")
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass


def test_cache_put_get_valid() -> None:
    import tempfile

    d = tempfile.mkdtemp()
    cm = CacheManager(d)
    key = "validkey123"
    cm.put(key, {"data": 42})
    assert cm.get(key) == {"data": 42}


# ---- Phase A regression ----


def test_b1_phase_a_status_enum() -> None:
    from uvie.domain.enums import Status

    assert len(Status) == 8
    assert Status.COMPLETED.value == "completed"


def test_b1_phase_a_source_normalization() -> None:
    from uvie.application.perception_adapter import _normalize_source_type
    from uvie.domain.enums import SourceType

    assert _normalize_source_type("cv") == SourceType.CV
    assert _normalize_source_type("totally_unknown") == SourceType.UNKNOWN


def test_b1_phase_a_bbox_alias() -> None:
    from uvie.domain.perception import BBox, BoundingBox

    assert BBox is BoundingBox
