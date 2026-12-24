# 08 — Backward Compatibility and Migration

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Phase A Preservation

Phase A changes must remain intact:
- Status enum (8 values).
- PerceptionResult.status (str→Status with coercion).
- BBox = BoundingBox alias.
- Provenance.from_evidence().
- Claim.attributes field.
- _normalize_source_type() helper.
- _SOURCE_TO_STATUS mapping.
- finding_to_claim() / claim_to_finding() conversion functions.
- All 506 tests.

## 2. Breaking Changes Identified

| Change | Impact | Migration |
|---|---|---|
| Finding.finding_id: UUID → str | Callers expecting UUID break | Coerce: `UUID(id)` if str is UUID format. Accept both in constructor. |
| Evidence.evidence_id: UUID → str | Same as above | Same coercion. |
| EvidenceEnvelope.provenance: dict → ProvenanceRecord | Consumers reading dict fields break | Keep dict, add typed field alongside. |
| EvidenceFusion.fuse() input types: dict → typed | Callers passing dicts break | Accept both dict and typed. Convert dict→typed internally. |

## 3. Migration Strategy

### 3.1 Additive first

All Phase B changes are additive:
- New fields have defaults.
- New types are optional.
- Old interfaces remain functional.
- Deprecation warnings for old patterns.

### 3.2 Deprecation timeline

| Version | Action |
|---|---|
| 2.2.2 | Add new fields/types alongside old. Deprecation warnings. |
| 2.3.0 | Remove dict-based fusion inputs (typed only). |
| 3.0.0 | Remove UUID-based IDs (str only). Remove dict provenance (typed only). |

### 3.3 API response compatibility

- All existing response shapes preserved.
- New fields are additive (optional in JSON).
- `extra="ignore"` on Pydantic models ensures forward compat.

---

## 4. Risks

| Risk | Mitigation |
|---|---|
| ID type change breaks serialization | Coerce in constructor. Update tests. |
| ProvenanceRecord duplicates Provenance | Serve different serialization needs (Pydantic vs dataclass). |
| Fusion input type change breaks callers | Accept both dict and typed. |

---

*Document 08 of 11. See `09_PHASE_B_TESTING_AND_ACCEPTANCE_PLAN.md` for testing.*
