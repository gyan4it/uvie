# C1.2 — Test and Validation Report

**Document:** UVIE 2.2.1 Phase C1.2 — Test and Validation Evidence  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged)  
**Interpreter:** `C:\UVIE\uvie\.venv\Scripts\python.exe`

---

## 1. Gate results (measured)

| Gate | Command | Result |
|---|---|---|
| Full test suite | `python -m pytest -q` | **700 passed, 3 warnings** (19.53 s); baseline after C1.1 was 672 passed / 3 warnings → +28 new C1.2 tests |
| Lint | `python -m ruff check src tests` | **All checks passed!** |
| Format | `python -m ruff format --check src tests` | **147 files already formatted** (C1.1 baseline: 145) |
| Typing | `python -m mypy src` | **Success: no issues found in 75 source files** (C1.1 baseline: 74) |
| Focused compatibility suites | `pytest tests/unit/test_c1_2_rest_orchestrator_wiring.py tests/unit/test_c1_1_mcp_orchestrator_wiring.py tests/unit/test_api_routes.py tests/unit/test_sdk_client.py tests/unit/test_phase_a_contracts.py tests/unit/test_b1_evidence_identity.py ... test_b6_evidence_fusion_integration.py -q` | **293 passed, 1 warning** |
| New C1.2 suite | `pytest tests/unit/test_c1_2_rest_orchestrator_wiring.py -q` | **28 passed, 1 warning** |

The 3 full-suite warnings are pre-existing dependency warnings (Starlette
`httpx` deprecation, `fitz` API deprecation, PIL decompression-bomb warning).
No new warning was introduced by C1.2 code (`HTTP_422_UNPROCESSABLE_CONTENT`
is used instead of the deprecated `HTTP_422_UNPROCESSABLE_ENTITY`).

---

## 2. New test file: `tests/unit/test_c1_2_rest_orchestrator_wiring.py` (28 tests)

| Area | Coverage |
|---|---|
| A. Construction & injection (4) | `create_default_app()` yields `PolicyTaskRouter` supporting `image.analyze`/`visual_question` and one `DefaultVisualReasoningOrchestrator` shared by routes, `app.state`, and `ToolRegistry` with the same 5 service instances; `create_app()` injection; shared builder consistency with `build_default_server()`; request schema defaults. |
| B. `/v1/perceive` (5) | Delegation to `reason_perception()` with full v2.0 key set and `reason()` not called; invalid request → 422; real orchestrator partial result with ERROR-level OCR evidence excluded from fusion and one capability failing; exception mapping; explicit `503` when no orchestrator injected. |
| C. `/v1/analyze/visual_question` (4) | Delegation to `reason()` only; schema validation (missing/empty question → 422, whitespace handled by sanitizer); real orchestrator partial result when VLM fails (limitations preserved, `model_interpretation=None`); validation/fusion failure payload preserved. |
| D. Existing routes & MCP parity (2) | OpenAPI path/method inventory exactly 8 endpoints; exact `/v1/health`, `/v1/analyze/image` response key set, and 200 responses for colors/document/layout/video; REST `/v1/perceive` output parity with MCP `uvie_perceive` on identical injected services. |
| E. Security & error mapping (9 parametrized + 3) | Traversal/outside-root/empty/UNC paths → 403 `PATH_NOT_ALLOWED` with no path leakage; 9 error cases (404 `FILE_NOT_FOUND`, 400 `INVALID_ARGUMENT`, 400 `MODEL_NOT_CONFIGURED`, 503 `ADAPTER_UNAVAILABLE`, 415 `MEDIA_UNSUPPORTED`, 422 `MEDIA_INVALID`, 500 `INTERNAL_ERROR`, 500 for unknown `.code`, 403 `PATH_NOT_ALLOWED`) verifying exact `{code, message, retryable}` keys and no sensitive paths/tracebacks; `OUTPUT_SCHEMA_INVALID` → 422; `MODEL_TIMEOUT` → 504. |
| F. Serialization (1) | UUID, timezone-aware datetime, StrEnum, frozen dataclass, nested Pydantic model, `None`, and empty collections serialized to JSON. |

---

## 3. Hardware / resource observation during validation

During one intermediate full-suite run, 31 PDF-related tests failed together
with `{'status': 'error', 'error': {'code': 'RAM_INSUFFICIENT', 'message':
'CRITICAL: only 953 MB free of 7884 MB ...'}}` from the existing resource gate —
the same failure class documented as a transient 24-failure run in
`C1_1_REMAINING_LIMITATIONS.md`. A direct diagnostic script
(`C:\Users\Gyan4\AppData\Local\Temp\opencode\diag_pdf.py`) reproduced the
exact gate response. Health measurement at 20:46 showed 1347 MB free / 7884 MB
(`CAUTION - free RAM < 1500 MB`). No source workaround was applied; after the
gate threshold was cleared, the full suite was clean (700 passed). This is an
environment memory-pressure effect, not a C1.2 code regression. No heavy jobs
were run in parallel.

---

*Document: C1_2_TEST_AND_VALIDATION_REPORT.md*
