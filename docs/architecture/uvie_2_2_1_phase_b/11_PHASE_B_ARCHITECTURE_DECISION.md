# 11 — Phase B Architecture Decision

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Phase A status:** PASS WITH LIMITATIONS (closure audit complete)

---

## 1. Major Phase B Design Decisions

### 1.1 Evidence identity: str, not UUID

All evidence IDs should be `str` (UUID4 format), not `UUID` objects. This eliminates the UUID↔str conversion loss in Finding↔Claim conversion. Migration: coerce UUID→str in constructors (backward compat).

### 1.2 Provenance: separate from Evidence, typed in envelope

`Provenance` (domain dataclass) and `ProvenanceRecord` (envelope Pydantic model) serve different serialization needs. `Evidence` does not contain a `Provenance` object. They are composed in `EvidenceEnvelope` via the `provenance` dict and the new typed `provenance_record` field.

### 1.3 Conversion diagnostics: optional, additive

Existing `finding_to_claim()` and `claim_to_finding()` remain unchanged (return single object). New `*_with_diagnostics()` functions return `(object, ConversionResult)`. Callers choose.

### 1.4 Evidence relationships: 6 types

`SUPPORTS`, `CONTRADICTS`, `DERIVED_FROM`, `CORROBORATES`, `LOCATED_IN`, `SAME_AS`. Justified by existing fusion needs. `SUPERSEDES`, `REFINES`, `DEPENDS_ON` deferred.

### 1.5 Evidence validation: 3 severity levels

ERROR (excludes from fusion), WARNING (includes with warnings), INFO (advisory). Validation is lightweight (field checks only).

### 1.6 Fusion: typed inputs, enhanced conflicts

Replace `list[dict]` with typed `Measurement`, `TextBlock`, `Claim`. Add spatial and semantic conflict detection. Wire VIRL. Keep dict-based overloads for backward compat.

---

## 2. Proposed Implementation Sequence

1. **B1: Evidence Identity** (3-4 days) — str IDs, parent-child relationships.
2. **B2: Provenance Architecture** (2-3 days) — typed provenance, ProvenanceRecord.
3. **B3: Conversion Diagnostics** (2-3 days) — ConversionResult, *_with_diagnostics.
4. **B4: Evidence Relationships** (2-3 days) — 6 relationship types.
5. **B5: Evidence Validation** (2-3 days) — EvidenceValidator, rules.
6. **B6: Evidence Fusion Integration** (3-4 days) — typed fusion, VIRL, spatial conflicts.

Total: 14-20 days.

---

## 3. Files Created (Phase B planning)

| # | Document | Purpose |
|---|---|---|
| 01 | `01_PHASE_B_BASELINE_AUDIT.md` | Repository baseline, existing evidence implementations, gaps |
| 02 | `02_EVIDENCE_IDENTITY_SPECIFICATION.md` | Evidence ID stability, parent-child, deduplication |
| 03 | `03_PROVENANCE_ARCHITECTURE.md` | Typed provenance, ProvenanceRecord, capture points |
| 04 | `04_CONVERSION_DIAGNOSTICS_SPECIFICATION.md` | ConversionResult, *_with_diagnostics, severity levels |
| 05 | `05_EVIDENCE_RELATIONSHIP_MODEL.md` | 6 relationship types, EvidenceRelation, GraphEdge integration |
| 06 | `06_EVIDENCE_VALIDATION_RULES.md` | 17 validation rules, 3 severity levels, invalid/incomplete handling |
| 07 | `07_EVIDENCE_FUSION_INTEGRATION_PLAN.md` | Typed fusion, enhanced conflicts, VIRL integration |
| 08 | `08_BACKWARD_COMPATIBILITY_AND_MIGRATION.md` | Phase A preservation, breaking changes, migration timeline |
| 09 | `09_PHASE_B_TESTING_AND_ACCEPTANCE_PLAN.md` | 6 new test files, 72+ tests, acceptance criteria |
| 10 | `10_PHASE_B_IMPLEMENTATION_ROADMAP.md` | 6 stages, 14-20 days, rollback per stage |
| 11 | `11_PHASE_B_ARCHITECTURE_DECISION.md` | This document |

---

## 4. Unresolved Architectural Questions

1. Should `Finding.finding_id` change from UUID to str in Phase B or be deferred to Phase C? (Recommendation: Phase B, with coercion for backward compat.)
2. Should `ProvenanceRecord` replace `provenance: dict` entirely or coexist? (Recommendation: coexist, remove dict in 3.0.0.)
3. Should evidence validation be mandatory (reject invalid) or advisory (warn only)? (Recommendation: advisory for WARNING/INFO, mandatory for ERROR.)
4. Should `EvidenceRelation` be added to `PerceptionResult` or only to `PerceptionGraph`? (Recommendation: PerceptionGraph only, to keep PerceptionResult simple.)

---

## 5. Risks and Resource Implications

| Risk | Impact | Mitigation |
|---|---|---|
| ID type change (UUID→str) breaks callers | Medium | Coerce in constructor. Update tests. |
| ProvenanceRecord duplicates Provenance | Low | Serve different serialization needs. |
| Fusion input type change breaks callers | Medium | Accept both dict and typed. |
| 14-20 days effort | High | Break into 6 independently testable stages. |
| Memory overhead from parent tracking | Low | parent_evidence_ids is list[str], minimal. |

---

## 6. Recommended First Implementation Stage

**Stage B1: Evidence Identity** (3-4 days).

Rationale:
1. Lowest risk (additive, ID change is backward-compatible with coercion).
2. Highest foundational value (stable IDs enable all subsequent stages).
3. Clear acceptance criteria (round-trip preserves ID).
4. No dependency on other Phase B stages.

First concrete task: Change `Finding.finding_id` from `UUID` to `str` with coercion in constructor.

---

## 7. Final Status

**PHASE B — DESIGN REVIEW REQUIRED**

No source code has been modified. No tests have been changed. No dependencies installed. The 11 planning documents are ready for review.

Stop and wait for explicit approval before modifying application source code.