# C1 — Design Review Report

**Document:** UVIE 2.2.1 Phase C1 — Orchestrator Wiring Design Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Phase B status:** PASS WITH LIMITATIONS (closure audit complete)

---

## 1. Findings

### 1.1 Existing architecture

- Two orchestration paths exist: MCP `_run_unified_pipeline` (inline) and REST `image_service.analyze()` (VLM only).
- `DefaultVisualReasoningOrchestrator` is fully implemented (reason, validation, fusion) but not instantiated in production.
- `LayoutAnalysisService` is not wired in `build_default_server()` (constructed ad-hoc in tools.py).
- REST uses `_FakeTaskRouter` (stub) instead of `PolicyTaskRouter`.
- REST has 5 endpoints vs MCP's 11 tools (no perceive, visual_question, compare, audit, tile, pdf).
- REST error handling only catches `MediaValidationError` and `PathSecurityError`.

### 1.2 Proposed C1 architecture

- Single canonical entry point: `VisualReasoningOrchestrator.reason()`.
- MCP and REST both call orchestrator. Fallback to current path if orchestrator is None.
- VIRL wired into orchestrator's VLM inference path.
- Provenance captured in all services.
- PDF extraction moved to application service.
- REST gains `/v1/perceive` and `/v1/analyze/visual_question` endpoints.
- REST error handling fixed (all exception types caught).

### 1.3 Gaps identified

| Gap | Severity | Description |
|---|---|---|
| G-C1-1 | P1 | `_run_unified_pipeline` (320 lines) must move to orchestrator. Medium effort. |
| G-C1-2 | P1 | `_handle_analyze_pdf` (470 lines) must move to application service. Medium-high effort. |
| G-C1-3 | P2 | REST `_FakeTaskRouter` must be replaced with `PolicyTaskRouter`. Low effort. |
| G-C1-4 | P2 | REST missing 2 endpoints (perceive, visual_question). Low effort. |
| G-C1-5 | P2 | REST error handling incomplete (only 2 of 8 exception types caught). Low effort. |
| G-C1-6 | P2 | LayoutAnalysisService not wired in build_default_server. Low effort. |

### 1.4 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Output shape change | Medium | Preserve exact output. Add parity tests. |
| REST error handling change | Low | Additive (new error codes). |
| Orchestrator wiring may break tests | Medium | Fallback to current path if orchestrator is None. |
| PDF extraction may introduce regressions | Medium | Decompose carefully. Keep existing tests. |
| VIRL wiring may add latency | Low | VIRL is lightweight. |

---

## 2. Readiness decision

**C1 is READY WITH CONDITIONS.**

Conditions:
1. Fallback to current path when orchestrator is None (test compatibility).
2. Preserve exact output shapes (no breaking changes).
3. Add parity tests before removing `_run_unified_pipeline`.
4. Decompose PDF handler carefully (keep existing tests).
5. No new heavyweight dependencies.

---

## 3. C1 readiness

**C1 is READY for implementation** (with conditions above).

All Phase B components are defined, tested, and documented. The integration points are clearly identified. The compatibility constraints are documented. The implementation sequence is dependency-ordered.

**Recommended starting point:** Stage C1.1 (Orchestrator wiring in MCP server).

---

*Document: C1_DESIGN_REVIEW_REPORT.md*  
*Phase C1 design review complete. Stop and wait for explicit authorization before implementing.*