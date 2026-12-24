# 09 — Phase B Testing and Acceptance Plan

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Test Categories

### 1.1 Unit tests (new)

| Test file | Purpose | Count (est.) |
|---|---|---|
| `test_evidence_identity.py` | Evidence ID stability, parent-child, deduplication | 15 |
| `test_provenance_architecture.py` | ProvenanceRecord, typed provenance, from_evidence | 12 |
| `test_conversion_diagnostics.py` | ConversionResult, *_with_diagnostics functions | 10 |
| `test_evidence_relationships.py` | EvidenceRelationType, EvidenceRelation, GraphEdge | 8 |
| `test_evidence_validation.py` | EvidenceValidator, rule violations | 15 |
| `test_evidence_fusion_v2.py` | Typed fusion, spatial conflicts, VIRL integration | 12 |

### 1.2 Integration tests (new)

| Test | Purpose |
|---|---|
| `test_evidence_traceability.py` | End-to-end: CV→Finding→Claim→Fusion with parent IDs preserved. |
| `test_provenance_completeness.py` | Every evidence record has engine, method, timestamp. |
| `test_conversion_no_silent_loss.py` | Conversion diagnostics accurately reflect losses. |

### 1.3 Existing tests (preserved)

- 506 existing tests must continue to pass.
- Phase A contract tests (83 tests) must pass unchanged.

---

## 2. Acceptance Criteria

| Gate | Requirement |
|---|---|
| P0 defects | 0 remaining (from Phase A) |
| New unit tests | ≥ 72 (6 files × 12 avg) |
| Test pass rate | 100% |
| Ruff errors | 0 |
| Mypy errors | 0 |
| Evidence identity | Round-trip preserves ID |
| Provenance | Every record has engine + method + timestamp |
| Conversion diagnostics | No silent information loss |
| Evidence relationships | 6 relationship types defined |
| Evidence validation | ERROR/WARNING/INFO levels working |
| Fusion | Typed inputs accepted, spatial conflicts detected |

---

## 3. Performance constraints

- Evidence identity: O(1) per record.
- Provenance: O(1) per record.
- Validation: O(n) per evidence item (field checks only).
- Fusion: O(n×m) for conflict detection (n CV, m VLM claims).
- Memory: evidence records are frozen dataclasses (immutable, cacheable).

---

*Document 09 of 11. See `10_PHASE_B_IMPLEMENTATION_ROADMAP.md` for implementation stages.*
