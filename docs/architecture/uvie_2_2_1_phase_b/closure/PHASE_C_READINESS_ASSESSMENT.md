# Phase C Readiness Assessment

**Document:** UVIE 2.2.1 Phase B — Phase C Readiness Assessment  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. What Phase C must integrate

Phase C is the **canonical orchestration and production integration** phase. It must:

1. Extract `_run_unified_pipeline` from `tools.py` into `VisualReasoningOrchestrator`.
2. Wire `VisualReasoningOrchestrator` into MCP `build_default_server()` and REST `create_default_app()`.
3. Wire VIRL into the orchestrator's VLM inference path.
4. Wire provenance capture into all services.
5. Wire typed relationships into `build_perception_graph()`.
6. Wire `EvidenceValidator` into all service entry points.
7. Wire `EvidenceEnvelope` creation into orchestrator output.
8. Extract `_handle_analyze_pdf` orchestration into application service.
9. Align REST endpoints with MCP capabilities (add perceive, visual_question).
10. Fix REST error handling (catch all exception types).

## 2. Exact existing entry points

| Entry point | File | Function | Current behavior |
|---|---|---|---|
| MCP server | `adapters/mcp/server.py` | `build_default_server()` | Creates services, NOT orchestrator. Tools use `_run_unified_pipeline`. |
| REST app | `api/app.py` | `create_default_app()` | Uses `_FakeTaskRouter`. 5 endpoints. |
| REST routes | `api/routes.py` | `create_router()` | 5 routes. No perceive/visual_question/compare/audit/tile/pdf. |
| CLI | `cli.py` | `main()` | 12 commands. `perceive` calls MCP tool. |
| Visual reasoning | `visual_reasoning_service.py` | `DefaultVisualReasoningOrchestrator.reason()` | Exists but not wired. Now uses validation + fusion (B6). |
| Image analysis | `image_analysis_service.py` | `ImageAnalysisService.analyze()` | VLM only. Has `image.layout` special-case (DEF-007). |
| MCP tools | `adapters/mcp/tools.py` | `ToolRegistry.call_tool()` | 11 tools. `_run_unified_pipeline` (320 lines). `_handle_analyze_pdf` (470 lines). |

## 3. MCP and REST integration requirements

### MCP changes (Phase C)

1. `build_default_server()` instantiates `VisualReasoningOrchestrator`.
2. `ToolRegistry` accepts `orchestrator` parameter.
3. `uvie_analyze_image` → calls `orchestrator.reason()` instead of `_run_unified_pipeline()`.
4. `uvie_perceive` → calls `orchestrator.reason()` with vlm_policy="auto".
5. All other tools remain unchanged (colors, OCR, layout, video, compare, audit, tile, pdf).
6. `_run_unified_pipeline` body moved to orchestrator. Method removed from tools.py.

### REST changes (Phase C)

1. `create_default_app()` uses `PolicyTaskRouter` (not `_FakeTaskRouter`).
2. `create_router()` accepts `orchestrator` parameter.
3. Add `POST /v1/perceive` (compound perception).
4. Add `POST /v1/analyze/visual_question` (visual Q&A).
5. Fix error handling: catch `ModelNotConfiguredError`, `AdapterUnavailableError`.
6. `analyze_video` response wrapped in `{status, result}` for consistency.

## 4. Required compatibility constraints

1. **MCP tool response shapes must not change.** Existing MCP clients depend on current output.
2. **REST endpoint response shapes must not change** (existing 5 endpoints). New endpoints are additive.
3. **CLI commands must not change.** All 12 commands preserved.
4. **Config schema must not break.** New fields have defaults.
5. **Evidence types must remain backward-compatible.** No type changes without migration.
6. **Phase A/B tests must pass.** 653 tests must remain green.

## 5. Dependencies and implementation order

### Phase C stages

1. **C1: Orchestrator wiring** (2-3 days)
   - Instantiate VisualReasoningOrchestrator in build_default_server().
   - Pass to ToolRegistry and create_router.
   - Update MCP tools to call orchestrator for analyze_image and perceive.
   - Remove _run_unified_pipeline body (move to orchestrator).

2. **C2: REST alignment** (2-3 days)
   - Replace _FakeTaskRouter with PolicyTaskRouter.
   - Add /v1/perceive and /v1/analyze/visual_question endpoints.
   - Fix error handling.

3. **C3: VIRL wiring** (1-2 days)
   - Wire VIRL into orchestrator's VLM inference path.
   - Classify adapter responses.

4. **C4: Provenance capture** (1-2 days)
   - Populate Provenance fields in all services.
   - Create EvidenceEnvelope in orchestrator output.

5. **C5: PDF extraction** (2-3 days)
   - Extract _handle_analyze_pdf into application service.
   - Decompose into smaller functions.

6. **C6: Integration testing** (2-3 days)
   - MCP↔REST parity tests.
   - End-to-end perception pipeline.
   - PDF analysis regression.

Total: 10-16 days.

### Dependencies

- Phase B: All 6 stages complete (PASS WITH LIMITATIONS).
- Phase A: Complete (PASS WITH LIMITATIONS).
- No new dependencies required.

## 6. Performance and security risks

| Risk | Impact | Mitigation |
|---|---|---|
| Orchestrator extraction may change output shape | Medium | Preserve exact output shape. Add parity tests. |
| REST error handling change may break clients | Low | Additive (new error codes, not removed). |
| VIRL wiring may add latency | Low | VIRL is lightweight (schema validation). |
| Provenance capture may add overhead | Low | Fields populated from existing data (no extra I/O). |
| PDF extraction may introduce regressions | Medium | Decompose carefully. Keep existing tests. |

## 7. Acceptance criteria

| Gate | Requirement |
|---|---|
| P0 defects | 0 remaining |
| P1 defects | ≤ 3 remaining (documented) |
| Test count | ≥ 680 (653 + 27 new) |
| Test pass rate | 100% |
| Ruff errors | 0 |
| Mypy errors | 0 |
| MCP/REST parity | Identical output for shared endpoints |
| Orchestrator wired | MCP and REST use VisualReasoningOrchestrator |
| VIRL wired | VLM responses produce terminal outcomes |
| No duplicate orchestration | _run_unified_pipeline removed from tools.py |

---

## 8. Phase C readiness

**Phase C is READY for implementation.**

All Phase B components are defined, tested, and documented. The integration points are clearly identified. The compatibility constraints are documented. The implementation sequence is dependency-ordered.

**Recommended starting point:** Stage C1 (Orchestrator wiring).

**Stop and wait for explicit authorization before starting Phase C.**