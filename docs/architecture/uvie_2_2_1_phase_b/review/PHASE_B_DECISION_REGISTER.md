# Phase B Decision Register

**Document:** UVIE 2.2.1 Phase B — Independent Architecture Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Decisions

### D-01: Evidence identity type (UUID vs str)

| Option | Pros | Cons |
|---|---|---|
| A: Keep UUID internally, convert at boundaries | No breaking changes. Tests pass. Round-trip works for valid UUIDs. | Edge case: non-UUID claim_ids generate new UUID. |
| B: Change to str (Phase B original plan) | Eliminates conversion loss entirely. | Breaks 15+ test files, schemas.py, API serialization. |
| C: Dedicated canonical ID (new type) | Clean separation. | Overkill for current scope. |

**Decision:** Option A. Keep UUID internally. Add `str_id` property for serialization. Do NOT change domain type.

**Rationale:** The conversion loss only affects non-UUID claim_ids (edge case). All normal UUID-based IDs round-trip losslessly. Changing to str is unnecessary and disruptive.

### D-02: EvidenceEnvelope as canonical transport

| Option | Pros | Cons |
|---|---|---|
| A: Make EvidenceEnvelope the canonical contract | Unified cross-subsystem exchange. | Breaks existing AnalysisResult/PerceptionResult consumers. |
| B: Keep as cross-subsystem exchange format | No breaking changes. Additive. | Two evidence representations. |

**Decision:** Option B. EvidenceEnvelope is for cross-subsystem exchange (UVIE↔LiGeo). AnalysisResult/PerceptionResult remain primary contracts.

**Rationale:** EvidenceEnvelope is Pydantic (serialization-focused). Domain types are dataclasses (computation-focused). Different purposes.

### D-03: EvidenceFusion integration point

| Option | Pros | Cons |
|---|---|---|
| A: Fusion in VisualReasoningOrchestrator | Single canonical pathway. | Requires orchestrator (Phase C). |
| B: Fusion in MCP tools (current) | Works now. | Duplicate pathway. Transport has business logic. |

**Decision:** Option A. One canonical fusion pathway through the orchestrator. MCP tools call orchestrator (Phase C).

**Rationale:** Consistent with Phase A finding (DEF-001: duplicate orchestration paths).

### D-04: CacheManager path traversal

**Classification:** LOW (not exploitable in production — keys always come from fingerprint()).

**Decision:** Add defensive sanitization in `_path()`. Validate hex format. Not a Phase B requirement but should be done.

### D-05: JobQueue reliability bugs

**Classification:** P2 reliability issues, not evidence/provenance.

**Decision:** Move to separately scoped reliability phase. Do NOT include in Phase B.

### D-06: Provenance authority

**Decision:** Domain `Provenance` is authoritative. `ProvenanceRecord` (envelope) is derived via `from_provenance()` factory. `Provenance.from_evidence()` remains a conversion helper with limited data.

### D-07: Conversion diagnostics

**Decision:** Optional, additive. Existing functions unchanged. New `*_with_diagnostics()` functions return `(object, ConversionResult)`. Must preserve source/destination identity, warnings, omissions, errors, schema version.

### D-08: Evidence relationships location

**Decision:** Relationships belong in `PerceptionGraph` (already has `GraphEdge`). Domain-level `EvidenceRelation` is optional (add if needed for serialization). 6 types: SUPPORTS, CONTRADICTS, DERIVED_FROM, CORROBORATES, LOCATED_IN, SAME_AS.

### D-09: Evidence validation severity

**Decision:** ERROR (excludes from fusion), WARNING (includes with warnings), INFO (advisory). Validation is lightweight (field checks only).

### D-10: Evidence identity change scope

**Decision:** Do NOT change `Finding.finding_id` from UUID to str. Keep UUID internally. Add `str_id` property. Update conversion functions to preserve identity without type change.

---

*Document: PHASE_B_DECISION_REGISTER.md*
