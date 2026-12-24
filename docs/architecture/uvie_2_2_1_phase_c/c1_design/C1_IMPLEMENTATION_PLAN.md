# C1 — Implementation Plan

**Document:** UVIE 2.2.1 Phase C1 — Orchestrator Wiring Design Review  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Ordered implementation tasks

### Stage C1.1: Orchestrator wiring in MCP server (2-3 days)

**Files to change:**
- `src/uvie/adapters/mcp/server.py` — Add `orchestrator` param to `UvieMCPServer.__init__`. Instantiate `DefaultVisualReasoningOrchestrator` in `build_default_server()`. Pass to `ToolRegistry`.
- `src/uvie/adapters/mcp/tools.py` — Add `orchestrator` param to `ToolRegistry.__init__`. Update `uvie_analyze_image` and `uvie_perceive` handlers to call orchestrator if available, fall back to current path if None.

**New tests:**
- `test_mcp_orchestrator_wiring.py` — Verify orchestrator is instantiated. Verify analyze_image calls orchestrator. Verify fallback when orchestrator is None.

**Dependencies:** Phase B (all stages complete).
**Risks:** Output shape change. Mitigation: preserve exact output, add parity tests.
**Acceptance:** MCP analyze_image and perceive use orchestrator. Fallback works. All existing tests pass.

### Stage C1.2: REST alignment (2-3 days)

**Files to change:**
- `src/uvie/api/app.py` — Replace `_FakeTaskRouter` with `PolicyTaskRouter`. Instantiate `DefaultVisualReasoningOrchestrator`. Pass to `create_router()`.
- `src/uvie/api/routes.py` — Add `orchestrator` param. Add `/v1/perceive` and `/v1/analyze/visual_question` endpoints. Fix error handling (catch ModelNotConfiguredError, AdapterUnavailableError).
- `src/uvie/api/schemas.py` — Add `PerceiveRequest`, `VisualQuestionRequest` schemas.

**New tests:**
- `test_rest_orchestrator_wiring.py` — Verify orchestrator is used. Verify new endpoints. Verify error handling.

**Dependencies:** C1.1.
**Risks:** REST error handling change may break clients. Mitigation: additive (new error codes).
**Acceptance:** REST uses orchestrator. New endpoints work. Error codes correct. All existing tests pass.

### Stage C1.3: VIRL wiring (1-2 days)

**Files to change:**
- `src/uvie/application/visual_reasoning_service.py` — Wire VIRL into VLM inference path. Call `VIRL.process_response()` on adapter output. Use `to_fusion_claims()` for fusion.

**New tests:**
- `test_virl_integration.py` — Verify VLM responses produce terminal outcomes. Verify claims are extracted and validated.

**Dependencies:** C1.1.
**Risks:** VIRL may add latency. Mitigation: VIRL is lightweight (schema validation only).
**Acceptance:** VLM responses produce VIRL terminal outcomes. Claims extracted and validated.

### Stage C1.4: Provenance capture (1-2 days)

**Files to change:**
- `src/uvie/application/image_analysis_service.py` — Populate Provenance fields (engine, model_id, model_digest, duration_ms).
- `src/uvie/application/document_analysis_service.py` — Populate Provenance (engine="tesseract", method="adaptive_preprocessing").
- `src/uvie/application/layout_analysis_service.py` — Populate Provenance (engine="opencv", method="contour_detection").
- `src/uvie/application/color_analysis_service.py` — Populate Provenance (engine="pillow", method="palette_extraction").
- `src/uvie/application/video_analysis_service.py` — Populate Provenance (engine="opencv", method="frame_sampling").
- `src/uvie/application/visual_reasoning_service.py` — Create EvidenceEnvelope from fused evidence.

**New tests:**
- `test_provenance_capture.py` — Verify provenance fields populated in service output.

**Dependencies:** C1.1.
**Risks:** Provenance capture may add overhead. Mitigation: fields populated from existing data (no extra I/O).
**Acceptance:** All services populate Provenance. EvidenceEnvelope created in orchestrator output.

### Stage C1.5: PDF extraction (2-3 days)

**Files to change:**
- `src/uvie/adapters/mcp/tools.py` — Extract `_handle_analyze_pdf` orchestration into application service. Decompose into `_validate_pdf_args()`, `_ingest_pdf()`, `_rasterize_pages()`, `_run_vlm_selection()`, `_cleanup_temp()`.

**New tests:**
- `test_pdf_orchestration.py` — Verify PDF analysis still works after decomposition.

**Dependencies:** C1.1.
**Risks:** PDF extraction may introduce regressions. Mitigation: Decompose carefully. Keep existing tests.
**Acceptance:** No single function exceeds 100 lines. All existing PDF tests pass.

### Stage C1.6: Integration testing (2-3 days)

**New tests:**
- `test_mcp_rest_parity.py` — Verify MCP and REST produce identical output for shared endpoints.
- `test_end_to_end_perception.py` — End-to-end perception pipeline.
- `test_pdf_regression.py` — PDF analysis regression.

**Dependencies:** C1.1-C1.5.
**Acceptance:** All tests pass. MCP/REST parity verified.

---

## 2. Source files likely to change

| File | Stage | Change |
|---|---|---|
| `src/uvie/adapters/mcp/server.py` | C1.1 | Add orchestrator |
| `src/uvie/adapters/mcp/tools.py` | C1.1, C1.5 | Add orchestrator param, remove _run_unified_pipeline, extract PDF |
| `src/uvie/api/app.py` | C1.2 | Replace _FakeTaskRouter, add orchestrator |
| `src/uvie/api/routes.py` | C1.2 | Add endpoints, fix error handling |
| `src/uvie/api/schemas.py` | C1.2 | Add PerceiveRequest, VisualQuestionRequest |
| `src/uvie/application/visual_reasoning_service.py` | C1.3 | Wire VIRL |
| `src/uvie/application/image_analysis_service.py` | C1.4 | Populate Provenance |
| `src/uvie/application/document_analysis_service.py` | C1.4 | Populate Provenance |
| `src/uvie/application/layout_analysis_service.py` | C1.4 | Populate Provenance |
| `src/uvie/application/color_analysis_service.py` | C1.4 | Populate Provenance |
| `src/uvie/application/video_analysis_service.py` | C1.4 | Populate Provenance |
| `src/uvie/application/pdf_analysis_service.py` | C1.5 | New file (extracted from tools.py) |

## 3. New tests required

| Test file | Count (est.) | Stage |
|---|---|---|
| `test_mcp_orchestrator_wiring.py` | 5 | C1.1 |
| `test_rest_orchestrator_wiring.py` | 8 | C1.2 |
| `test_virl_integration.py` | 5 | C1.3 |
| `test_provenance_capture.py` | 8 | C1.4 |
| `test_pdf_orchestration.py` | 5 | C1.5 |
| `test_mcp_rest_parity.py` | 6 | C1.6 |
| `test_end_to_end_perception.py` | 5 | C1.6 |
| `test_pdf_regression.py` | 5 | C1.6 |

Total new tests: ~47.

## 4. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Output shape change | Medium | Preserve exact output. Add parity tests. |
| REST error handling change | Low | Additive (new error codes). |
| Orchestrator wiring may break tests | Medium | Fallback to current path if orchestrator is None. |
| PDF extraction may introduce regressions | Medium | Decompose carefully. Keep existing tests. |
| VIRL wiring may add latency | Low | VIRL is lightweight. |

## 5. Acceptance criteria

- All 653+ tests pass.
- Ruff 0 errors. Mypy 0 errors.
- MCP/REST parity verified.
- Orchestrator wired into both transports.
- VIRL wired into VLM path.
- No duplicate orchestration paths.
- All existing test suites pass.

---

*Document: C1_IMPLEMENTATION_PLAN.md*  
*See C1_ARCHITECTURE_DECISION_RECORD.md for decisions.*