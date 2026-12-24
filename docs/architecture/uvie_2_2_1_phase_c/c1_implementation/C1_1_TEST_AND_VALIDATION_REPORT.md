# C1.1 — Test and Validation Report

**Document:** UVIE 2.2.1 Phase C1.1 — Test and Validation Results  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Interpreter:** `C:\UVIE\uvie\.venv\Scripts\python.exe`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged; no commits made)  
**Final Status: PASS WITH LIMITATIONS**

---

## 1. Gate results (measured, post-C1.1)

| Gate | Command | Baseline | Post-C1.1 | Verdict |
|---|---|---|---|---|
| Full test suite | `python -m pytest -q` | 653 passed, 3 warnings | **672 passed, 3 warnings** (18.48s) | **PASS** (+19 new tests, 0 regressions) |
| Lint | `python -m ruff check src tests` | 0 errors | **All checks passed!** | **PASS** |
| Format | `python -m ruff format --check src tests` | 0 issues | **145 files already formatted** | **PASS** |
| Type check | `python -m mypy src` | 0 errors in 74 files | **Success: no issues found in 74 source files** | **PASS** |

Focused suites (measured):

| Suite | Command | Result |
|---|---|---|
| New C1.1 wiring tests | `pytest tests/unit/test_c1_1_mcp_orchestrator_wiring.py -q` | **19 passed** (1.48s) |
| MCP suites | `pytest tests/unit/test_mcp_tools.py tests/unit/test_mcp_analyze_pdf.py tests/unit/test_tile_inference.py tests/unit/test_deadline_reliability.py tests/unit/test_concurrency_safety.py -q` | **78 passed** (9.43s) |
| Phase A contracts | `pytest tests/unit/test_phase_a_contracts.py -q` | **83 passed** |
| Phase B1–B6 | `pytest tests/unit/test_b1_evidence_identity.py ... test_b6_evidence_fusion_integration.py -q` | **147 passed** |

---

## 2. New C1.1 test inventory

`tests/unit/test_c1_1_mcp_orchestrator_wiring.py` (19 tests):

| Group | Tests | What is verified |
|---|---|---|
| Dependency construction | `test_build_default_server_constructs_single_shared_orchestrator`, `test_uvie_mcp_server_injects_orchestrator_into_registry` | One shared `DefaultVisualReasoningOrchestrator`; shared service instances; injection into `ToolRegistry`. |
| MCP delegation | `test_analyze_image_delegates_to_injected_orchestrator`, `test_perceive_delegates_to_injected_orchestrator`, `test_pdf_perception_calls_route_through_orchestrator` | Production tools call `orchestrator.reason_perception` with expected arguments; legacy inline pipeline forbidden via monkeypatch on PDF route. |
| Fallback | `test_legacy_fallback_when_orchestrator_is_none` | Callers without injected orchestrator still execute successfully via `_legacy_run_unified_pipeline`. |
| Exact parity | `test_orchestrator_backed_output_matches_legacy_parity` (2 params: `uvie_analyze_image`, `uvie_perceive`), `test_tiled_analyze_image_parity` | Deep equality after normalizing only per-run UUIDs and wall-clock timing keys. |
| Contract stability | `test_tool_names_and_input_schemas_unchanged`, `test_serialization_of_domain_objects_through_mcp_mechanism` | 11 tool names, object schemas, JSON serializability of domain objects via `default=str`. |
| Phase B behavior | `test_phase_b_error_evidence_excluded_from_fusion`, `test_partial_results_preserve_valid_evidence` | ERROR-level OCR evidence excluded from fusion while raw evidence retained; best-effort capability failure preserves valid channels. |
| Security & errors | `test_invalid_path_rejected_before_orchestrator_call`, `test_orchestrator_exceptions_are_mapped_safely` (3 params), `test_invalid_vlm_policy_raises_value_error`, `test_error_mapping_helper_unchanged` | Path security runs before dispatch; `ValueError`/`AdapterUnavailableError`/`INTERNAL_ERROR` mapped without leaking internals; invalid policy rejected. |

---

## 3. Evidence of output parity

Parity is asserted by full recursive dictionary comparison of MCP tool responses
between a `ToolRegistry` with `orchestrator=None` (legacy inline pipeline) and a
`ToolRegistry` with `DefaultVisualReasoningOrchestrator` backed by identical
service doubles. Only two classes of values are normalized:

1. Per-run UUIDs (`<UUID>`), because `AnalysisResult.request_id`,
   `PerceptionResult.job_id`, and generated `TextBlock.block_id` are fresh each run.
2. Wall-clock timing keys `timing_ms`, `inference_ms`, `total_ms` (`<TIMING>`).

All structural and semantic keys — including the 13 `perception` keys, graph
nodes/edges, fusion dict, measurements, OCR blocks, claims, tiling metadata,
and legacy `AnalysisResult` fields — match exactly for standard, tiled, and
PDF per-page perception calls.

An interim parity diagnostic (`work_c11_parity_diag.py`) was used to reconcile
two real differences before finalizing:
- tile-local layout geometry was aligned to `OpenCVLayoutAnalyzer()` on crops
  (matching legacy tiled boxes);
- `_FakeLayoutService` in the parity tests was changed to delegate to the real
  OpenCV analyzer so both paths received identical geometry.

The temporary diagnostic script was removed after reconciliation.

---

## 4. Design review conditions verification

| C1 design review condition | Verification |
|---|---|
| Fallback when orchestrator is `None` | `test_legacy_fallback_when_orchestrator_is_none`; optional constructor parameter. |
| Exact output shapes preserved | 3 parity tests across `uvie_analyze_image`, `uvie_perceive`, tiling, and PDF routing; 78 MCP tests pass. |
| Parity tests before removing `_run_unified_pipeline` | `_run_unified_pipeline` and `_legacy_run_unified_pipeline` both retained; parity tests added. |
| No new heavyweight dependencies | No dependency files touched; only stdlib + already-installed `PIL`/OpenCV/PyMuPDF used. |

---

## 5. Known caveats

- One transient full-suite failure (24 failed / 629 passed) was observed earlier
  before C1.1 changes; it was not reproducible in the baseline or any post-C1.1
  run (653 and 672 passed respectively). No speculative fix was applied.
- C1.1 is scope-limited: REST, VIRL, production provenance capture, PDF handler
  extraction, typed fusion output migration, semantic/temporal conflicts, and
  JobQueue reliability remain deferred (see `C1_1_REMAINING_LIMITATIONS.md`).
  Hence **PASS WITH LIMITATIONS** rather than unconditional PASS.

---

## 6. Decision

**PASS WITH LIMITATIONS** — all validation gates pass with zero regressions and
19 new focused tests; limitations are exclusively the explicit C1.1 exclusions
documented in `C1_1_REMAINING_LIMITATIONS.md`. Work stops here pending explicit
authorization for C1.2 or any later stage.

---

*Document: C1_1_TEST_AND_VALIDATION_REPORT.md*
