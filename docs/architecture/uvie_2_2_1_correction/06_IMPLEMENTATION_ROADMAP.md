# 06 — Implementation Roadmap

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Phase A: Domain Contracts

**Objective:** Establish canonical domain types and eliminate duplicates.

**Defects addressed:** DEF-004, DEF-005, DEF-006, DEF-014, DEF-016, DEF-019

### Entry criteria
- Repository is clean (commit `77f57cd`).
- All existing tests pass (423 passed).
- Specification documents 01-05 reviewed and approved.

### Tasks
1. Add `PENDING`, `RUNNING`, `PARTIAL`, `SKIPPED`, `FAILED`, `CANCELLED` to `Status` enum (enums.py:30-33).
2. Change `PerceptionResult.status` from `str` to `Status` (perception.py:139). Update `to_dict()`.
3. Add `status`, `statement`, `confidence_basis` fields to `Finding` (models.py:54-63). Add defaults.
4. Add `engine`, `model_id`, `coordinate_space`, `source_hash`, `preprocessing` fields to `Evidence` (models.py:65-75).
5. Add `BBox = BoundingBox` alias in perception.py.
6. Add `Claim = Finding` alias in perception.py.
7. Add `Provenance.from_evidence()` factory method.
8. Update `perception_adapter.py` to populate new fields.

### Exit criteria
- `BBox is BoundingBox` and `Claim is Finding` are True.
- `Status` has 8 members.
- `PerceptionResult.status` is `Status` enum.
- All 423+ tests pass.
- Mypy 0 errors.
- Ruff 0 errors.

### Estimated effort
- 2-3 days (domain changes + adapter updates + test updates).

---

## Phase B: Application Services

**Objective:** Fix service-level defects and consolidate routers.

**Defects addressed:** DEF-007, DEF-010, DEF-015, DEF-017, DEF-020, DEF-023, DEF-027

### Entry criteria
- Phase A complete and verified.

### Tasks
1. Remove `image.layout` special-case from `ImageAnalysisService.analyze()` (image_analysis_service.py:76-105).
2. Consolidate routers: remove `DefaultTaskRouter`, replace `_FakeTaskRouter` with `PolicyTaskRouter`.
3. Expand `task_to_adapter` mapping to cover all 7 Task enum values.
4. Extend VLM cache to store findings/evidence (bump schema version).
5. Add explicit `capabilities` parameter to `VisualReasoningOrchestrator.reason()`.
6. Improve conflict detection in `EvidenceFusion` (scope number extraction, add spatial conflicts).
7. Add connection pooling to `OllamaAdapter` (reuse httpx.Client).
8. Add page-level timeout to `PdfIngestor`.

### Exit criteria
- `ImageAnalysisService` only handles VLM tasks.
- Single router implementation (`PolicyTaskRouter`).
- VLM cache stores and retrieves findings.
- All tests pass.

### Estimated effort
- 3-4 days.

---

## Phase C: Canonical Orchestration

**Objective:** Extract unified pipeline from transport adapter into application service.

**Defects addressed:** DEF-001, DEF-002, DEF-003, DEF-009, DEF-011, DEF-012, DEF-013, DEF-018

### Entry criteria
- Phase B complete and verified.

### Tasks
1. Create `VisualReasoningOrchestrator` as the canonical orchestration service (extend `DefaultVisualReasoningOrchestrator`).
2. Extract `_run_unified_pipeline` body into `orchestrator.reason()` method.
3. Move `_raster_complexity_signals`, `_vlm_complexity_score`, `_vlm_page_budget`, `_select_vlm_pages` to application layer.
4. Move PDF orchestration (`_handle_analyze_pdf`) to an application service or orchestrator method.
5. Instantiate `LayoutAnalysisService` and `VisualReasoningOrchestrator` in `build_default_server()`.
6. Instantiate in `create_default_app()` (replace `_FakeTaskRouter`).
7. Update MCP tools to call orchestrator and serialize results.
8. Update REST routes to call orchestrator (add missing endpoints).
9. Fix asset mutation (preserve asset_id).
10. Replace `except: pass` with structured error logging.
11. Use typed `PerceptionResult` instead of manual dict construction.
12. Decompose `_handle_analyze_pdf` into smaller functions.

### Exit criteria
- `tools.py` contains only tool definitions, dispatch, path resolution, serialization.
- MCP and REST produce identical output for same input.
- No `except: pass` in production code.
- `PerceptionResult` is used as typed object.
- All tests pass.

### Estimated effort
- 5-7 days.

---

## Phase D: Evidence Integrity

**Objective:** Wire evidence fusion, VIRL, and envelope into production.

**Defects addressed:** DEF-021, DEF-028

### Entry criteria
- Phase C complete and verified.

### Tasks
1. Wire `VIRL` into orchestrator's VLM inference path.
2. Connect `EvidenceFusion` output to `EvidenceEnvelope`.
3. Wire `CacheManager` into PDF perception flow.
4. Add provenance tracking to all evidence records.
5. Implement conflict detection improvements (DEF-020).

### Exit criteria
- VLM responses produce VIRL terminal outcomes in production.
- Evidence envelope is populated with fused evidence.
- PDF analysis uses cached VLM results on repeat.
- All tests pass.

### Estimated effort
- 3-4 days.

---

## Phase E: Reliability and Security

**Objective:** Fix resource management, security, and error visibility.

**Defects addressed:** DEF-008, DEF-013, DEF-024, DEF-025, DEF-026

### Entry criteria
- Phase D complete and verified.

### Tasks
1. Add `atexit` cleanup for PDF temp files.
2. Add startup sweep of `uvie_pdf_pages/` directory.
3. Use `tempfile.TemporaryDirectory()` context manager.
4. Improve error messages for allowed roots.
5. Add per-page timeout to PDF ingestion.
6. Replace all `except: pass` with structured logging (if not done in Phase C).
7. Add connection pooling (if not done in Phase B).

### Exit criteria
- No stale temp files after crash.
- All errors are logged and surfaced.
- Error messages include configuration guidance.
- All tests pass.

### Estimated effort
- 2-3 days.

---

## Phase F: Integration and Acceptance Testing

**Objective:** Verify all changes with comprehensive testing.

### Entry criteria
- Phases A-E complete and verified.

### Tasks
1. Run full test suite (target: 423+ tests pass).
2. Add integration tests for MCP ↔ REST parity.
3. Add real-model evaluation tests (opt-in).
4. Add security tests (path traversal, prompt injection).
5. Add cleanup tests (temp file leak, cache correctness).
6. Add performance tests (memory budget, timeout compliance).
7. Update documentation and API reference.
8. Final code review and merge.

### Exit criteria
- All tests pass.
- MCP and REST produce identical output.
- No P0 or P1 defects remain.
- Resource policy compliance verified.
- Documentation updated.

### Estimated effort
- 3-5 days.

---

## Total Estimated Effort

| Phase | Effort | Defects |
|---|---|---|
| A: Domain contracts | 2-3 days | 6 |
| B: Application services | 3-4 days | 7 |
| C: Canonical orchestration | 5-7 days | 8 |
| D: Evidence integrity | 3-4 days | 2 |
| E: Reliability and security | 2-3 days | 5 |
| F: Integration and acceptance | 3-5 days | — |
| **Total** | **18-26 days** | **28** |

---

*Document 06 of 10. See `07_TESTING_AND_ACCEPTANCE_PLAN.md` for the testing plan.*
