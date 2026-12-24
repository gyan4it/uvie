# Phase B Revised Implementation Sequence

**Document:** UVIE 2.2.1 Phase B — Independent Architecture Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Revised Stage Order

### Stage B1: Evidence Identity (revised, 2-3 days)

**Objective:** Add parent-child relationships and identity stability WITHOUT changing ID types.

**Files affected:**
- `src/uvie/domain/perception.py` (add `parent_evidence_ids` to Region, TextBlock, Measurement, Claim)
- `src/uvie/domain/models.py` (add `parent_evidence_ids` to Finding, Evidence)
- `src/uvie/application/perception_adapter.py` (populate parent_evidence_ids during conversion)
- `src/uvie/domain/perception.py` (add `str_id` property to Finding, Evidence)

**Tests:** test_evidence_identity.py (15 tests)
**Backward compat:** Additive (new field with default). No type changes.
**Resource impact:** Minimal (list[str] field).
**Acceptance:** parent_evidence_ids populated. Round-trip preserves identity. All 506+ tests pass.

### Stage B2: Provenance Architecture (2-3 days)

**Objective:** Type provenance in EvidenceEnvelope. Extend Provenance with new fields.

**Files affected:**
- `src/uvie/domain/perception.py` (extend Provenance: model_digest, adapter, duration_ms, parent_evidence_ids, transformation_history)
- `src/uvie/domain/evidence_envelope.py` (add ProvenanceRecord, typed field alongside dict)
- `src/uvie/application/perception_adapter.py` (update from_evidence)

**Tests:** test_provenance_architecture.py (12 tests)
**Backward compat:** Additive. Keep dict provenance.
**Resource impact:** Minimal.
**Acceptance:** Provenance has 12 fields. EvidenceEnvelope has both dict and typed.

### Stage B3: Conversion Diagnostics (2-3 days)

**Objective:** Add structured conversion diagnostics.

**Files affected:**
- `src/uvie/application/perception_adapter.py` (add ConversionResult, *_with_diagnostics)
- `src/uvie/domain/perception.py` (add ConversionResult if domain-level)

**Tests:** test_conversion_diagnostics.py (10 tests)
**Backward compat:** Existing functions unchanged. New functions additive.
**Resource impact:** Minimal.
**Acceptance:** Diagnostics accurately reflect preserved/transformed/omitted fields.

### Stage B4: Evidence Relationships (2-3 days)

**Objective:** Define relationship vocabulary and integrate with PerceptionGraph.

**Files affected:**
- `src/uvie/domain/perception.py` (add EvidenceRelationType, EvidenceRelation)
- `src/uvie/domain/perception_graph.py` (update GraphEdge.relation to accept enum or str)
- `src/uvie/application/evidence_fusion.py` (use typed relationships)

**Tests:** test_evidence_relationships.py (8 tests)
**Backward compat:** GraphEdge.relation accepts str or enum.
**Resource impact:** Minimal.
**Acceptance:** 6 relationship types defined. GraphEdge accepts both.

### Stage B5: Evidence Validation (2-3 days)

**Objective:** Add validation rules and EvidenceValidator.

**Files affected:**
- `src/uvie/domain/perception.py` (add EvidenceValidator)
- `src/uvie/application/evidence_fusion.py` (call validator before fusion)

**Tests:** test_evidence_validation.py (15 tests)
**Backward compat:** Validation is advisory (WARNING/INFO) by default.
**Resource impact:** Minimal (field checks only).
**Acceptance:** ERROR-level violations exclude evidence. WARNING-level include with warnings.

### Stage B6: Evidence Fusion Integration (3-4 days)

**Objective:** Wire VIRL, typed inputs, spatial conflicts, relationships into fusion.

**Files affected:**
- `src/uvie/application/evidence_fusion.py` (typed inputs, enhanced conflicts)
- `src/uvie/application/virl.py` (wire into fusion)
- `src/uvie/application/visual_reasoning_service.py` (use fusion)
- `src/uvie/adapters/mcp/tools.py` (use typed fusion — but NOT orchestration extraction, that's Phase C)

**Tests:** test_evidence_fusion_v2.py (12 tests) + integration tests
**Backward compat:** Accept both dict and typed inputs.
**Resource impact:** Minimal.
**Acceptance:** Typed inputs accepted. Spatial conflicts detected. VIRL wired.

---

## Total Estimated Effort

| Stage | Effort | Dependencies |
|---|---|---|
| B1: Evidence Identity (revised) | 2-3 days | Phase A |
| B2: Provenance Architecture | 2-3 days | B1 |
| B3: Conversion Diagnostics | 2-3 days | B1, B2 |
| B4: Evidence Relationships | 2-3 days | B1 |
| B5: Evidence Validation | 2-3 days | B1, B4 |
| B6: Evidence Fusion Integration | 3-4 days | B1-B5 |
| **Total** | **13-19 days** | |

---

## Key changes from original roadmap

1. **B1 scope reduced:** No UUID→str change. Only add parent_evidence_ids and str_id property.
2. **CacheManager sanitization:** Moved to a separate defensive fix (not a Phase B stage).
3. **JobQueue fixes:** Moved to separately scoped reliability phase.
4. **EvidenceEnvelope:** Not the canonical transport contract. Cross-subsystem exchange only.

---

*Document: PHASE_B_REVISED_IMPLEMENTATION_SEQUENCE.md*
