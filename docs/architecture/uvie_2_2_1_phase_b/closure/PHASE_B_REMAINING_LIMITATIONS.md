# Phase B Remaining Limitations

**Document:** UVIE 2.2.1 Phase B — Remaining Limitations  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Phase B implementation limitations

### B1: Evidence Identity

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| parent_evidence_ids not populated | Field exists but no production code sets it | Traceability incomplete | B6/Phase C |
| str_id not auto-serialized | Callers must use property explicitly | Minor inconvenience | Phase C |
| Cache security defensive only | Normal usage already safe | Low | Done |

### B2: Provenance Architecture

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| Provenance capture not wired | New fields (model_digest, duration_ms, etc.) not populated by services | Provenance records have defaults | Phase C |
| ProvenanceRecord additive | `provenance: dict` still primary | Two representations | 3.0.0 |
| from_evidence limited | Evidence lacks engine/model_id/source_hash | Defaults used | Phase C (extend Evidence) |

### B3: Conversion Diagnostics

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| Not wired into production | Diagnostic functions available but not called | No production diagnostics | Phase C |
| No diagnostics for to_perception_result | Main conversion function doesn't return diagnostics | Incomplete coverage | Future |
| No structured diagnostic API | Losses in attributes, not structured return | Less machine-parseable | Phase C |

### B4: Evidence Relationships

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| Not wired into graph construction | build_perception_graph uses free-form strings | Typed relationships unused | Phase C |
| No validation of directionality/cardinality | Defined but not enforced | Relationships may be invalid | B5 (done) / Phase C |
| GraphEdge accepts str or enum | Callers must handle both | Minor type complexity | Phase C |

### B5: Evidence Validation

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| Validator not wired into production | Available but not called by services | No production validation | Phase C |
| Basic coordinate validation | Only min>max and negative coords | No out-of-bounds check | Phase C |
| String-based graph validation | Uses string matching, not enum | Legacy compat maintained | Phase C |

### B6: Evidence Fusion Integration

| Limitation | Description | Impact | Deferred to |
|---|---|---|---|
| VIRL not wired | Available but not called | VLM claims not validated | Phase C |
| Basic spatial conflict | Only bbox overlap | No semantic spatial reasoning | Phase C |
| Semantic/temporal conflicts deferred | Requires color/timestamp data | Incomplete conflict detection | Phase C |
| Fusion returns dicts | Typed inputs converted internally | Not fully typed output | Phase C |
| Orchestrator not wired into MCP/REST | _run_unified_pipeline still used | Duplicate orchestration | Phase C |

---

## 2. Phase B production integration status

| Component | Defined | Tested | Wired into production? |
|---|---|---|---|
| Evidence identity (str_id, parent refs) | ✅ | ✅ | ❌ (no production caller sets parent refs) |
| Provenance (domain + envelope) | ✅ | ✅ | ❌ (no production caller creates ProvenanceRecord) |
| Conversion diagnostics | ✅ | ✅ | ❌ (diagnostic functions not called) |
| Evidence relationships | ✅ | ✅ | ❌ (not used in graph construction) |
| Evidence validation | ✅ | ✅ | ❌ (validator not called by services) |
| Evidence fusion (typed) | ✅ | ✅ | ⚠️ (VisualReasoningOrchestrator uses it, but orchestrator not wired into MCP/REST) |
| VIRL | ✅ | ✅ | ❌ (test-only) |
| EvidenceEnvelope | ✅ | ✅ | ❌ (no production caller) |

**Conclusion:** Phase B delivered well-tested contracts and components. Production integration is Phase C scope.

---

## 3. Phase C must integrate

1. Wire `VisualReasoningOrchestrator` into MCP `build_default_server()` and REST `create_default_app()`.
2. Replace `_run_unified_pipeline` in MCP tools with orchestrator call.
3. Replace REST `analyze_image` to use orchestrator.
4. Wire VIRL into orchestrator's VLM inference path.
5. Wire provenance capture into all services.
6. Wire typed relationships into `build_perception_graph()`.
7. Wire `EvidenceValidator` into all service entry points.
8. Wire `EvidenceEnvelope` creation into orchestrator output.
9. Extract `_handle_analyze_pdf` orchestration into application service.

---

## 4. What is NOT a Phase B limitation

- **Duplicate orchestration paths:** This is a Phase A/P0 defect (DEF-001), not a Phase B limitation. Phase B did not create new orchestration paths; it enhanced existing components.
- **Transport adapter business logic:** Phase A defect (DEF-003). Phase B did not add business logic to transport adapters.
- **Cache path traversal:** Defensive fix applied in B1. Not a limitation.
- **JobQueue bugs:** Moved to separate reliability phase. Not a Phase B limitation.

---

## 5. Summary

Phase B delivered 6 stages of evidence/provenance architecture:
- 9 modified source files
- 7 new test files (147 new tests)
- 11 spec documents + 4 review documents + 6 implementation reports
- All 653 tests pass, ruff 0, mypy 0

Known limitations are all related to **production wiring** (Phase C scope) or **advanced features** (semantic conflicts, temporal conflicts, typed fusion output). None are defects in the Phase B components themselves.