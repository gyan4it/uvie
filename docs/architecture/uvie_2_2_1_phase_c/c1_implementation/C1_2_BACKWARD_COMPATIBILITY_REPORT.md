# C1.2 — Backward Compatibility Report

**Document:** UVIE 2.2.1 Phase C1.2 — Backward Compatibility Assessment  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Status:** PASS WITH DOCUMENTED DEVIATIONS

---

## 1. Existing REST contracts (all preserved)

Verified against `tests/unit/test_api_routes.py`, `tests/unit/test_sdk_client.py`,
and the new inventory/parity tests in
`tests/unit/test_c1_2_rest_orchestrator_wiring.py`.

| Endpoint | Method / Path | Request fields | Success response | Status |
|---|---|---|---|---|
| Health | `GET /v1/health` | — | `{"status": "healthy", "service": "uvie"}` | Unchanged (200) |
| Image | `POST /v1/analyze/image` | `source`, `question?`, `detail`, `include_colors` | `{"status", "result": {request_id, api_version, task, summary, findings, evidence, measurements, limitations, model, timing_ms}}` | Unchanged (200) |
| Colors | `POST /v1/analyze/colors` | `source`, `palette_size` | `{"status": "completed", "result": {...}}` | Unchanged (200) |
| Document | `POST /v1/analyze/document` | `source` | `{"status": "completed", "result": {...}}` | Unchanged (200) |
| Layout | `POST /v1/analyze/layout` | `source` | `{"status": "completed", "result": {...}}` | Unchanged (200) |
| Video | `POST /v1/analyze/video` | `source`, `max_frames`, `fps` | Raw video service dict with top-level `status`, `frames`, ... | Unchanged (200) |

OpenAPI path inventory is exactly the 6 existing paths plus the 2 additive
paths. No methods, parameter names, defaults, or response keys were removed or
retyped.

### Intentional deviation from `C1_API_CONTRACTS.md` (video wrapping)

The design sketch suggested wrapping `/v1/analyze/video` in `{status, result}`.
This was **not** done because it would change existing response keys and break
both the C1.2 no-breaking-change requirement and `test_api_routes.py` (which
asserts `body["status"] == "completed"` and `body["frames"] == []`). The raw
response shape is preserved.

---

## 2. Additive endpoints (no interference)

| Endpoint | Request | Response |
|---|---|---|
| `POST /v1/perceive` | `PerceiveRequest(source, question?)` | `{"status": "completed", "result": perception_v2_0}` |
| `POST /v1/analyze/visual_question` | `VisualQuestionRequest(source, question)` | `{"status": "completed", "result": compound_reasoning_dict}` |

- `VisualQuestionRequest.question` adds `min_length=1`; this constrains only a
  new endpoint and cannot affect any existing client.
- OpenAPI exports `PerceiveRequest` and `VisualQuestionRequest`; `__all__` in
  `uvie.api` updated additively.

---

## 3. Error mapping compatibility and expansion

Previously, routes caught only `MediaValidationError` and `PathSecurityError`;
all other exceptions propagated as unhandled 500s or FastAPI validation errors.
C1.2 catches all exceptions and maps them through the approved curated table:

- Preserved: `PATH_NOT_ALLOWED` → 403, `MEDIA_INVALID` / `MEDIA_TOO_LARGE` /
  `OUTPUT_SCHEMA_INVALID` → 422, `MODEL_NOT_CONFIGURED` → 400,
  `ADAPTER_UNAVAILABLE` → 503, `INTERNAL_ERROR` → 500.
- Expanded (previously surfaced as 500 or unhandled): `FILE_NOT_FOUND` → 404,
  `INVALID_ARGUMENT` → 400, `MODEL_TIMEOUT` → 504, `MEDIA_UNSUPPORTED` → 415.
- All error responses retain the exact `{"code", "message", "retryable"}`
  detail shape; no stack traces, raw exception text, filesystem paths, or raw
  model output are returned.
- Existing 422 Pydantic request-validation responses from FastAPI are unchanged
  (they are raised before route handler execution).
- `ErrorDetail` local duplicate in `routes.py` was replaced by the existing
  Pydantic `ErrorDetail` in `schemas.py` with the same serialization shape.

---

## 4. MCP / C1.1 and Phase A / B compatibility

- `build_default_server()` now calls `build_default_dependencies(config)`,
  producing the same `PolicyTaskRouter`, cache, and service configuration as
  before (including `TesseractOCRAdapter(preprocess="adaptive")` and
  `project_roots.json` root merging). C1.1's 19 tests and the 78-test MCP
  focused suite remain green.
- MCP tool list, tool schemas, `uvie_analyze_image` / `uvie_perceive` /
  `uvie_analyze_pdf` delegation to `reason_perception()`, and
  `_legacy_run_unified_pipeline` fallback are untouched.
- Phase A domain contracts (`domain/errors.py`, `domain/models.py`,
  `domain/enums.py`, `domain/perception.py`, `domain/perception_graph.py`,
  `domain/evidence_envelope.py`) and Phase B1–B6 behavior are untouched.
  `ERROR`-level evidence exclusion from fusion and `WARNING`-level eligibility
  are preserved and verified via real orchestrator tests.
- No UUID identity, config schema, resource gate, timeout, or `_call_lock`
  changes.

---

## 5. Known compatibility caveats

1. Existing five REST analysis endpoints still call their injected services
   directly rather than going through `DefaultVisualReasoningOrchestrator`;
   doing so would change their public response keys. This is a deliberate
   compatibility choice and is tracked as a deferred versioned API migration.
2. `create_default_app()` now constructs a real `PolicyTaskRouter` with
   `OllamaAdapter` configured from `UvieConfig`, matching the MCP server.
   Callers that previously relied on `_FakeTaskRouter.capabilities() == {}`
   will now see the adapter's real capability dict; `route()` now enforces
   policy instead of unconditionally returning `"ollama"`. No public endpoint
   exposes `capabilities()` directly.
3. The two new endpoints return `503 ADAPTER_UNAVAILABLE` if an externally
   constructed `create_app()` omits `orchestrator`; `create_default_app()` and
   `build_default_server()` always inject one.

---

*Document: C1_2_BACKWARD_COMPATIBILITY_REPORT.md*
