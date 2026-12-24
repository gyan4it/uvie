# 10 — Phase B Implementation Roadmap

**Document:** UVIE 2.2.1 Phase B — Evidence and Provenance Architecture  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Stage B1: Evidence Identity (3-4 days)

**Objective:** Stabilize evidence IDs and add parent-child relationships.

**Files affected:**
- `src/uvie/domain/models.py` (Finding.finding_id: UUID→str, Evidence.evidence_id: UUID→str)
- `src/uvie/domain/perception.py` (add parent_evidence_ids to Region, TextBlock, Measurement, Claim)
- `src/uvie/application/perception_adapter.py` (update conversions for str IDs)

**Tests:** test_evidence_identity.py (15 tests)
**Backward compat:** Coerce UUID→str in constructor. Accept both.
**Resource impact:** Minimal (str vs UUID, same memory).
**Acceptance:** Round-trip preserves ID. All 506+ tests pass.

## Stage B2: Provenance Architecture (2-3 days)

**Objective:** Type provenance in EvidenceEnvelope. Extend Provenance with new fields.

**Files affected:**
- `src/uvie/domain/perception.py` (extend Provenance)
- `src/uvie/domain/evidence_envelope.py` (add ProvenanceRecord, typed field)
- `src/uvie/application/perception_adapter.py` (update from_evidence)

**Tests:** test_provenance_architecture.py (12 tests)
**Backward compat:** Additive. Keep dict provenance.
**Resource impact:** Minimal (frozen dataclass).
**Acceptance:** Provenance has 12 fields. EvidenceEnvelope has both dict and typed.

## Stage B3: Conversion Diagnostics (2-3 days)

**Objective:** Add structured conversion diagnostics.

**Files affected:**
- `src/uvie/application/perception_adapter.py` (add ConversionResult, *_with_diagnostics)
- `src/uvie/domain/perception.py` (add ConversionResult if domain-level)

**Tests:** test_conversion_diagnostics.py (10 tests)
**Backward compat:** Existing functions unchanged. New functions are additive.
**Resource impact:** Minimal.
**Acceptance:** Diagnostics accurately reflect preserved/transformed/omitted fields.

## Stage B4: Evidence Relationships (2-3 days)

**Objective:** Define relationship vocabulary and integrate with PerceptionGraph.

**Files affected:**
- `src/uvie/domain/perception.py` (add EvidenceRelationType, EvidenceRelation)
- `src/uvie/domain/perception_graph.py` (update GraphEdge.relation)
- `src/uvie/application/evidence_fusion.py` (use typed relationships)

**Tests:** test_evidence_relationships.py (8 tests)
**Backward compat:** GraphEdge.relation accepts str or enum.
**Resource impact:** Minimal.
**Acceptance:** 6 relationship types defined. GraphEdge accepts both.

## Stage B5: Evidence Validation (2-3 days)

**Objective:** Add validation rules and EvidenceValidator.

**Files affected:**
- `src/uvie/domain/perception.py` (add EvidenceValidator)
- `src/uvie/application/evidence_fusion.py` (call validator before fusion)

**Tests:** test_evidence_validation.py (15 tests)
**Backward compat:** Validation is advisory (WARNING/INFO) by default.
**Resource impact:** Minimal (field checks only).
**Acceptance:** ERROR-level violations exclude evidence. WARNING-level include with warnings.

## Stage B6: Evidence Fusion Integration (3-4 days)

**Objective:** Wire VIRL, typed inputs, spatial conflicts, relationships into fusion.

**Files affected:**
- `src/uvie/application/evidence_fusion.py` (typed inputs, enhanced conflicts)
- `src/uvie/application/virl.py` (wire into fusion)
- `src/uvie/application/visual_reasoning_service.py` (use fusion)
- `src/uvie/adapters/mcp/tools.py` (use typed fusion)

**Tests:** test_evidence_fusion_v2.py (12 tests) + integration tests
**Backward compat:** Accept both dict and typed inputs.
**Resource impact:** Minimal.
**Acceptance:** Typed inputs accepted. Spatial conflicts detected. VIRL wired.

---

## Total Estimated Effort

| Stage | Effort | Dependencies |
|---|---|---|
| B1: Evidence Identity | 3-4 days | Phase A |
| B2: Provenance Architecture | 2-3 days | B1 |
| B3: Conversion Diagnostics | 2-3 days | B1, B2 |
| B4: Evidence Relationships | 2-3 days | B1 |
| B5: Evidence Validation | 2-3 days | B1, B4 |
| B6: Evidence Fusion Integration | 3-4 days | B1-B5 |
| **Total** | **14-20 days** | |

---

## Rollback

Each stage is independently testable. If a stage fails acceptance, revert that stage's changes only. Previous stages remain intact.

---

*Document 10 of 11. See `11_PHASE_B_ARCHITECTURE_DECISION.md` for final decision.*
