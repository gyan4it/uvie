# 05 — Evidence Relationship Model

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Current State

No explicit evidence relationships exist. `PerceptionResult.relationships` is `list[dict[str, Any]]` (empty in production). `PerceptionGraph` has `GraphEdge` with `relation: str` (free-form). No typed relationship vocabulary.

---

## 2. Proposed Relationship Vocabulary

### 2.1 Relationship types

| Relationship | Semantics | Example |
|---|---|---|
| `SUPPORTS` | Evidence A supports evidence B | OCR text supports VLM claim |
| `CONTRADICTS` | Evidence A contradicts evidence B | VLM says "5 items", OCR finds 3 |
| `DERIVED_FROM` | Evidence B is derived from evidence A | Claim derived from CV region |
| `CORROBORATES` | Evidence A independently confirms evidence B | Two OCR engines agree |
| `LOCATED_IN` | Evidence A is located within evidence B's region | Text block inside a CV region |
| `SAME_AS` | Evidence A and B refer to the same entity | Duplicate detection |

### 2.2 Justification

- `SUPPORTS` and `CONTRADICTS` are essential for evidence fusion (existing `EvidenceFusion` does crude version).
- `DERIVED_FROM` enables traceability (VLM claim → OCR text → CV region).
- `CORROBORATES` distinguishes independent confirmation from direct support.
- `LOCATED_IN` enables spatial reasoning (text inside region).
- `SAME_AS` enables deduplication.

`SUPERSEDES`, `REFINES`, `DEPENDS_ON` are deferred (not needed for current scope).

---

## 3. Proposed Data Structure

```python
class EvidenceRelationType(StrEnum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DERIVED_FROM = "derived_from"
    CORROBORATES = "corroborates"
    LOCATED_IN = "located_in"
    SAME_AS = "same_as"

@dataclass(frozen=True)
class EvidenceRelation:
    relation_id: str = field(default_factory=lambda: str(uuid4()))
    source_id: str  # Evidence A
    target_id: str  # Evidence B
    relation_type: EvidenceRelationType
    confidence: float | None = None
    created_at: datetime = field(default_factory=_utc_now)
```

### 3.1 Integration with PerceptionGraph

`GraphEdge.relation` (currently free-form str) should accept `EvidenceRelationType` values. Backward compat: accept any str, validate against enum if possible.

---

## 4. Affected Files

| File | Change |
|---|---|
| `src/uvie/domain/perception.py` | Add `EvidenceRelationType` enum and `EvidenceRelation` dataclass. |
| `src/uvie/domain/perception_graph.py` | Update `GraphEdge.relation` to accept enum or str. |
| `src/uvie/application/evidence_fusion.py` | Use typed relationships in fusion output. |

---

## 5. Acceptance Criteria

1. `EvidenceRelationType` has 6 members.
2. `EvidenceRelation` dataclass exists with source_id, target_id, relation_type.
3. `GraphEdge.relation` accepts both str and EvidenceRelationType.
4. All existing tests pass.

---

## 6. Risks and Trade-offs

| Risk | Mitigation |
|---|---|
| Adding relationships increases complexity | Relationships are optional (empty list by default). |
| Free-form str → enum migration | Accept both; validate when possible. |

---

*Document 05 of 11. See `06_EVIDENCE_VALIDATION_RULES.md` for validation rules.*
