# C1.3 — Test and Validation Report

**Document:** UVIE 2.2.1 Phase C1.3 — Test and Validation Evidence  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged)  
**Interpreter:** `C:\UVIE\uvie\.venv\Scripts\python.exe`

---

## 1. Gate results (measured)

| Gate | Command | Result |
|---|---|---|
| Full test suite | `python -m pytest -q` | **735 passed, 3 warnings** (23.50 s); C1.2 baseline was 700 passed / 3 warnings → +35 new C1.3 tests |
| Lint | `python -m ruff check src tests` | **All checks passed!** |
| Format | `python -m ruff format --check src tests` | **150 files already formatted** (C1.2 baseline: 147) |
| Typing | `python -m mypy src` | **Success: no issues found in 76 source files** (C1.2 baseline: 75) |
| New C1.3 unit + integration suites | `pytest -q tests/unit/test_c1_3_virl_production_integration.py tests/integration/test_c1_3_virl_transport_integration.py` | **35 passed, 1 warning** (3.29 s) |
| Focused C1.3 / MCP / REST / VIRL / API | `pytest -q tests/unit/test_c1_3_virl_production_integration.py tests/integration/test_c1_3_virl_transport_integration.py tests/unit/test_c1_1_mcp_orchestrator_wiring.py tests/unit/test_c1_2_rest_orchestrator_wiring.py tests/unit/test_mcp_tools.py tests/unit/test_api_routes.py tests/unit/test_virl.py` | **131 passed, 1 warning** (8.19 s) |
| Focused C1.3 + MCP/PDF + REST + VIRL + Retry + Phase A/B1–B6 + contracts (20 files) | `pytest -q tests/unit/test_c1_3_virl_production_integration.py tests/integration/test_c1_3_virl_transport_integration.py tests/unit/test_c1_1_mcp_orchestrator_wiring.py tests/unit/test_c1_2_rest_orchestrator_wiring.py tests/unit/test_mcp_tools.py tests/unit/test_mcp_analyze_pdf.py tests/unit/test_api_routes.py tests/unit/test_virl.py tests/unit/test_image_analysis_service.py tests/unit/test_deadline_reliability.py tests/unit/test_retry.py tests/unit/test_ollama_adapter.py tests/unit/test_phase_a_contracts.py tests/unit/test_b1_evidence_identity.py tests/unit/test_b2_provenance.py tests/unit/test_b3_conversion_diagnostics.py tests/unit/test_b4_evidence_relationships.py tests/unit/test_b5_evidence_validation.py tests/unit/test_b6_evidence_fusion_integration.py tests/contract/test_error_taxonomy.py tests/contract/test_schemas.py` | **438 passed, 1 warning** (17.44 s) |

The 3 full-suite warnings are pre-existing dependency warnings (Starlette
`httpx` deprecation, `fitz` API deprecation, PIL decompression-bomb warning).
No test was deleted, weakened, or skipped.

---

## 2. New test coverage

### `tests/unit/test_c1_3_virl_production_integration.py` (27 cases)

| Area | Coverage |
|---|---|
| Policy bounds | `max_retries` clamped to 0..3, backoff/timeouts clamped, bounded exponential backoff |
| Classification (10 parametrized) | `httpx.TimeoutException`, `httpx.RequestError`, `httpx.HTTPStatusError` 503/429/400, `ModelTimeoutError`, `AdapterUnavailableError`, `ModelNotConfiguredError`, `INTERNAL_ERROR`, `ValueError` → exact `(code, outcome)` with no raw text leakage |
| Bounded retries | transient transport retry → recovery; timeout retry with `timeout_occurred=True`; retry exhaustion preserves original code/outcome; `max_retries=0` → single attempt; permanent failures (3 parametrized) never retried; empty response retried then `OUTPUT_SCHEMA_INVALID` |
| Response validation | malformed JSON-looking output fails permanently with `FAILED_SCHEMA` / `OUTPUT_SCHEMA_INVALID` and zero claims; ordinary prose remains valid |
| Evidence integrity | VIRL claims stay diagnostics only (`source="model"`, `status="model_inferred"`), never `findings`/`evidence` or public keys |
| Delegation & memory | `capabilities`, `cache_identity`, `health_check`, `analyze_video`, `close` delegated; chunked sha256 for VIRL request only; original `MediaAsset` untouched |
| Deadline & cancellation | overall deadline stops retry and preserves original code; `cancellation_check` stops before next attempt; adapter cancellation not retried |
| Diagnostics & reuse | structured fields free of credential markers, paths, payloads and source names; reusable wrapper has no per-request state |

### `tests/integration/test_c1_3_virl_transport_integration.py` (8 cases)

Uses the real `OllamaAdapter` with `httpx.MockTransport` — no network, no model
download, no second inference engine:

1. `build_default_dependencies()` wraps one `OllamaAdapter` in one
   `ReliableVisionAdapter` sharing one VIRL layer and policy with config-derived
   `max_retries`.
2. `create_default_app()` and `build_default_server()` both construct
   `ReliableVisionAdapter(OllamaAdapter)` with identical policy.
3. REST and MCP share the exact adapter instance; REST recovers from an initial
   HTTP 503 on attempt 2, and the subsequent MCP call succeeds on attempt 1
   with matching diagnostics (`retry_scheduled` → `recovered_after_retry` →
   `first_attempt_success`).
4. Three invalid model outputs (`""`, `'{"claims": [{"statement": ""}]}'`,
   `"{not json}"`) are rejected with `OUTPUT_SCHEMA_INVALID` on REST and MCP
   direct VLM question, while unified perception retains deterministic measured
   channels with `claims == []` and `vlm.used == False`; no schema failure is
   retried.
5. `VIRLInferenceError` maps to the curated MCP error shape with original code
   and `retryable` flag.
6. Direct `ImageAnalysisService` construction with a plain unwrapped adapter
   still succeeds (existing DI preserved).

---

## 3. Test-driven fixes applied during C1.3

1. Discovered that `ClaimExtractor.extract()` coerces bad claim fields, so
   malformed structured JSON was not producing `FAILED_SCHEMA`; added
   `_structured_response_error()` to fail closed on malformed/structurally
   invalid JSON-looking output while leaving prose valid.
2. A deterministic deadline test caught retries continuing after
   `deadline_hit`; added explicit `not deadline_hit` guards in both retry
   branches and `_raise_failure()` recovery `"deadline_exceeded"`.
3. Added `httpx.HTTPStatusError` classification (408 → `MODEL_TIMEOUT`, 429 →
   `RATE_LIMITED`, 5xx → `MODEL_UNAVAILABLE`, other 4xx → permanent
   `FAILED_MODEL`) when the real `OllamaAdapter` surfaced HTTP 503 through
   `httpx.Client.post`.
4. Replaced `VIRL.build_request()`'s whole-file `f.read()` exposure with a
   chunked (1 MiB) sha256 on a copy for VIRL provenance only.

---

## 4. Hardware / resource observation during validation

One intermediate `python -m pytest -q` run produced **10 failed, 725 passed,
3 warnings in 24.44 s**: `test_concurrency_safety.py::test_concurrent_pdf_requests_do_not_overlap_vlm_calls`
(`assert False` in `all(response["status"] == "completed" ...)`) and nine
`test_deadline_reliability.py` PDF tests (`KeyError: 'result'`, i.e.
`{"status": "error"}` instead of a completed result).

Measured health immediately after that run
(`C:\Users\Gyan4\Tools\health\system_health.ps1`, 21:13:49):
**RAM free 768 MB / 7884 MB (90.3% used)**, CPU 36%,
`VERDICT: CRITICAL - free RAM < 1000 MB. Stop heavy work, clean leftovers.`
No leftover headless Chrome/Edge test processes. This matches the host
memory-pressure pattern documented in `C1_1_REMAINING_LIMITATIONS.md` and
`C1_2_TEST_AND_VALIDATION_REPORT.md`, where the same PDF tests emitted the
exact gate error `RAM_INSUFFICIENT: CRITICAL: only 953 MB free of 7884 MB
(88% used). Below minimum 1000 MB. Stop heavy work, free memory first.`

Verification of the transient nature:
- `pytest -q tests/unit/test_deadline_reliability.py::test_cancellation_is_reported_as_unsupported_with_a_reason --tb=short`
  passed at 21:15:31 with **1417 MB free / 7884 MB** (`CAUTION - free RAM < 1500 MB`).
- Focused 20-file suite (including all failing PDF tests) then passed 438 / 438.
- Final full `python -m pytest -q` passed **735 / 735** at ~1419 MB free.

No source workaround was applied for host memory pressure; no heavy jobs were
run in parallel. The exact gate message above was recorded in the earlier C1.2
run, not re-captured verbatim in the C1.3 failing run.

---

*Document: C1_3_TEST_AND_VALIDATION_REPORT.md*
