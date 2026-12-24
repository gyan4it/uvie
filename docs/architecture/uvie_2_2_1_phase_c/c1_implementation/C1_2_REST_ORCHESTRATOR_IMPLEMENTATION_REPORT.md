# C1.2 — REST Orchestrator Implementation Report

**Document:** UVIE 2.2.1 Phase C1.2 — REST Orchestrator Wiring  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged; no commits made)  
**Status:** PASS WITH LIMITATIONS (scope-limited, by design; validation recorded in `C1_2_TEST_AND_VALIDATION_REPORT.md`)

---

## 1. Objective and scope

Integrate the canonical `VisualReasoningOrchestrator` into the REST application,
add the two additive endpoints defined in `C1_API_CONTRACTS.md`, replace
`_FakeTaskRouter` with `PolicyTaskRouter`, and complete the approved REST error
mapping while preserving every existing REST method, path, request field,
response key/type, status code, path security rule, and C1.1 MCP behavior.

Explicitly excluded (not started): C1.3 VIRL production wiring, C1.4 production
provenance capture, C1.5 PDF handler extraction, typed fusion output migration,
spatial/semantic/temporal conflict detection, JobQueue reliability, temp-file
crash recovery, database schema changes, MCP tool redesign, new compare/audit/
tile/PDF endpoints, and unrelated services.

---

## 2. Key architectural decision: one shared dependency graph

`src/uvie/application/default_dependencies.py` (new) centralizes default
construction of the application service graph and the single canonical
`DefaultVisualReasoningOrchestrator`:

```text
UvieConfig
  └─ build_default_dependencies(config)  ← shared by MCP and REST
       ├─ OllamaAdapter → PolicyTaskRouter(RoutingPolicy)
       ├─ CacheManager + DefaultResultNormalizer → ImageAnalysisService
       ├─ PillowColorAnalyzer → ColorAnalysisService
       ├─ TesseractOCRAdapter(preprocess="adaptive") → DocumentAnalysisService
       ├─ OpenCVLayoutAnalyzer → LayoutAnalysisService
       ├─ OpenCVVideoProcessor → VideoAnalysisService
       └─ DefaultVisualReasoningOrchestrator(5 services)  ← ONE instance per app/server
```

- `create_default_app()` now uses `build_default_dependencies()` instead of the
  local `_FakeTaskRouter` and duplicated service construction.
- `build_default_server()` (C1.1) now uses the same builder, eliminating
  divergent transport construction without changing MCP behavior.
- `create_app()` accepts an optional `orchestrator` parameter (default `None`
  for existing test configurations) and injects the **same instance** into:
  1. `create_router(...)` for the two orchestrated REST endpoints;
  2. `app.state.orchestrator`;
  3. `ToolRegistry(..., orchestrator=orchestrator)` on `app.state.tool_registry`.

No circular imports (application layer has no REST/MCP imports), no global
mutable state, no duplicate orchestration engine, no new heavyweight
dependencies, no background workers.

### `PolicyTaskRouter` contract verification (requirement check)

`src/uvie/application/routing.py` defines `PolicyTaskRouter(adapters, policy)`
implementing `TaskRouter` with `route()`, `supports()`, `capabilities()`,
`health_check()`, and `analyze_image()`/`analyze_video()` delegation. Its
`RoutingPolicy` maps `"image.analyze"`, `"visual_question"`, and
`"image.layout"` to `"ollama"` with capability fallback enabled. This matches
the C1.1 MCP construction exactly; the only material difference from
`_FakeTaskRouter` is that `capabilities()` now returns the adapter's real
capability dict and `route()` enforces the policy instead of unconditionally
returning `"ollama"`. Tests verify both `"image.analyze"` and
`"visual_question"` are supported.

---

## 3. Files modified / added

| File | Change |
|---|---|
| `src/uvie/application/default_dependencies.py` | **New.** Shared default service graph + one canonical orchestrator builder. |
| `src/uvie/api/app.py` | Removed `_FakeTaskRouter`; `create_default_app()` uses shared builder and `PolicyTaskRouter`; `create_app()` accepts and injects `orchestrator` into `create_router()`, `app.state`, and `ToolRegistry`. |
| `src/uvie/adapters/mcp/server.py` | `build_default_server()` now uses `build_default_dependencies()` (preserves C1.1 wiring and allowed-root merging). |
| `src/uvie/api/routes.py` | `create_router()` accepts optional `orchestrator`; added `/v1/perceive` → `orchestrator.reason_perception()` and `/v1/analyze/visual_question` → `orchestrator.reason()`; replaced narrow `except (MediaValidationError, PathSecurityError)` with full exception mapping; reused Pydantic `ErrorDetail`; added curated error registry fallback and `jsonable_encoder` serialization. |
| `src/uvie/api/schemas.py` | Added `PerceiveRequest`, `VisualQuestionRequest`, `PerceiveResponse`, `VisualQuestionResponse`. |
| `src/uvie/api/__init__.py` | Exported `PerceiveRequest` and `VisualQuestionRequest`. |
| `tests/unit/test_c1_2_rest_orchestrator_wiring.py` | **New.** 28 focused tests. |

No existing tests, Phase A/B contracts, UUID identity semantics, config schema,
or Git state were changed.

---

## 4. New endpoints

| Endpoint | Request schema | Orchestrator call | Response |
|---|---|---|---|
| `POST /v1/perceive` | `PerceiveRequest(source: str, question: str \| None = None)` | `orchestrator.reason_perception(asset, question)` | `{"status": "completed", "result": perception_v2_0}` |
| `POST /v1/analyze/visual_question` | `VisualQuestionRequest(source: str, question: str)` | `orchestrator.reason(question, asset)` | `{"status": "completed", "result": compound_reasoning_dict}` |

- `reason()` is **not** substituted with `reason_perception()` on
  `/v1/analyze/visual_question`; tests assert distinct method delegation.
- Both endpoints resolve the asset through the shared `_resolve_asset()`
  allowed-root validator before calling the orchestrator, so path security is
  identical to existing routes.
- When a test-configured app has `orchestrator=None`, the two endpoints return
  an explicit `503 ADAPTER_UNAVAILABLE` rather than constructing an ad-hoc
  orchestrator or silently switching engines.
- `VisualQuestionRequest.question` carries `min_length=1` (empty string → 422),
  a stricter additive validation than the sketch in `C1_API_CONTRACTS.md`;
  this affects only a new endpoint and never an existing contract.

---

## 5. Error mapping and safe serialization

`_handle_error()` reuses `_map_exception()` from `uvie.adapters.mcp.tools` for
stable codes, then resolves a **curated** `UvieError` from
`uvie.domain.errors.ERROR_REGISTRY` (with two curated entries for mapper codes
`FILE_NOT_FOUND` and `INVALID_ARGUMENT`, which are not registered in Phase A).
Response messages and `retryable` come exclusively from curated definitions;
raw exception text, stack traces, filesystem paths, and raw model output are
never returned. A `WARNING` log records code, HTTP status, and exception class
only.

`Pydantic.ValidationError` is checked before `_map_exception()` because it
subclasses `ValueError` (which the shared mapper maps to `INVALID_ARGUMENT`),
ensuring REST returns `OUTPUT_SCHEMA_INVALID` / 422 per the approved table.

Unrecognized `.code` attributes fall back to `INTERNAL_ERROR` / 500.

| Approved mapping | HTTP status | Code |
|---|---:|---|
| `MEDIA_INVALID` | 422 | `MEDIA_INVALID` |
| `PATH_NOT_ALLOWED` | 403 | `PATH_NOT_ALLOWED` |
| `MODEL_NOT_CONFIGURED` | 400 | `MODEL_NOT_CONFIGURED` |
| `ADAPTER_UNAVAILABLE` | 503 | `ADAPTER_UNAVAILABLE` |
| `MODEL_TIMEOUT` | 504 | `MODEL_TIMEOUT` |
| `FILE_NOT_FOUND` | 404 | `FILE_NOT_FOUND` |
| `INVALID_ARGUMENT` | 400 | `INVALID_ARGUMENT` |
| `OUTPUT_SCHEMA_INVALID` | 422 | `OUTPUT_SCHEMA_INVALID` |
| unexpected | 500 | `INTERNAL_ERROR` |

Additional registered codes are mapped safely (e.g. `MEDIA_UNSUPPORTED` → 415,
`MEDIA_TOO_LARGE` / `MEDIA_LIMIT_EXCEEDED` → 422, `RATE_LIMITED` → 429,
`RESOURCE_LIMIT` → 503). This preserves existing 403/422 behavior for
`PATH_NOT_ALLOWED` / `MEDIA_INVALID`.

New orchestrated responses use `fastapi.encoders.jsonable_encoder`, which
handles UUIDs, datetimes, StrEnums/Enums, dataclasses, nested Pydantic models,
evidence/provenance/validation violations, and partial results. Existing
`/analyze/image` continues to use `_result_to_dict()` unchanged.

---

## 6. Compatibility decisions and known deviations from design sketch

1. **Existing REST endpoints retain their exact response shapes.** In
   particular, `/v1/analyze/video` continues to return the raw service dict
   (`status`, `frames`, ...) — it is **not** wrapped in `{status, result}` as
   suggested in `C1_API_CONTRACTS.md`, because the C1.2 acceptance criteria
   explicitly require preserving all existing response keys/types and
   `test_api_routes.py` asserts `body["status"] == "completed"` and
   `body["frames"] == []`. See `C1_2_BACKWARD_COMPATIBILITY_REPORT.md`.
2. **Existing five analysis endpoints still call their injected application
   services directly.** The design sketch notes "Internal: uses orchestrator",
   but routing `/v1/analyze/image` through `reason_perception()` would change
   its response keys (`evidence`, `perception`, etc.) and break the compatibility
   requirement. The canonical orchestrator is authoritative for the two new
   endpoints and for all MCP perception tools; migrating legacy REST shapes is
   deferred to a versioned API change with explicit authorization.
3. **Orchestrator is required for default construction; optional only for
   external test fixtures.** No fallback to `_legacy_run_unified_pipeline`
   exists in REST.

---

## 7. Compatibility invariants verified

- ERROR-level evidence excluded from fusion; WARNING-level evidence eligible.
- Partial results preserved when one capability fails (both `/v1/perceive` and
  `/v1/analyze/visual_question` tested with real `DefaultVisualReasoningOrchestrator`).
- No fabricated provenance and no unsupported certainty introduced.
- No duplicate model/service construction per app; no new dependencies.
- REST `/v1/perceive` output matches MCP `uvie_perceive` output (normalized for
  per-run UUIDs and wall-clock timings) on identical injected services.
- Resource/timeout boundaries and `_call_lock` concurrency policy unchanged.

---

*Document: C1_2_REST_ORCHESTRATOR_IMPLEMENTATION_REPORT.md*
