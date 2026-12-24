# C1.3 — VIRL Production Integration Implementation Report

**Document:** UVIE 2.2.1 Phase C1.3 — VIRL Production Integration  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged; no commits made)  
**Status:** PASS WITH LIMITATIONS (scope-limited; validation recorded in `C1_3_TEST_AND_VALIDATION_REPORT.md`, limitations in `C1_3_REMAINING_LIMITATIONS.md`)

---

## 1. Objective and boundary

Integrate the existing VIRL (`src/uvie/application/virl.py`) into production VLM
inference at the **narrowest common boundary** shared by MCP and REST, without
adding a second inference engine, model client, cache, reliability policy,
transport-specific logic, global mutable state, circular imports, heavyweight
dependencies, or uncontrolled background tasks.

The selected boundary is `VisionModelAdapter.analyze_image()` in
`src/uvie/application/image_analysis_service.py`: the single VLM call site used
by the shared `DefaultVisualReasoningOrchestrator` and both transports.

Explicitly excluded (not started): C1.4 production provenance capture, C1.5 PDF
handler extraction, typed fusion output migration, spatial/semantic/temporal
conflict detection, `JobQueue` reliability, temp-file crash recovery, REST/MCP
redesign, database schema changes, and unrelated services.

---

## 2. Files changed (C1.3 only)

| File | Change |
|---|---|
| `src/uvie/application/inference_reliability.py` | **New.** Canonical production reliability boundary: `ReliabilityPolicy`, `InferenceDiagnostics`, `VIRLInferenceError`, `classify_exception()`, `_structured_response_error()`, `ReliableVisionAdapter`. |
| `src/uvie/application/default_dependencies.py` | **New (C1.2).** Extended in C1.3 to wrap the single `OllamaAdapter` in one `ReliableVisionAdapter` with one `VisionInferenceReliabilityLayer` and one `ReliabilityPolicy`; `DefaultDependencies` exposes `underlying_adapter`, `virl`, `reliability_policy`; `adapters = {"ollama": reliable_adapter}`. |
| `tests/unit/test_c1_3_virl_production_integration.py` | **New.** 27 unit test cases for policy, classification, retry/deadline/cancellation, validation, provenance, delegation, and diagnostics. |
| `tests/integration/test_c1_3_virl_transport_integration.py` | **New.** 8 integration tests proving one shared `ReliableVisionAdapter` around the real `OllamaAdapter` (via `httpx.MockTransport`) across REST and MCP. |

Existing VIRL (`virl.py`), `retry.py`, `resource_gate.py`, `tile_inference.py`,
`output_validator.py`, `image_analysis_service.py`, `api/app.py`, `api/routes.py`,
`adapters/mcp/server.py`, `adapters/mcp/tools.py`, `domain/errors.py`, and all
C1.1/C1.2/Phase A/B source files were **preserved unchanged** in C1.3.

---

## 3. Architecture and shared construction

```
build_default_dependencies(config)            # src/uvie/application/default_dependencies.py
  ├── underlying_adapter = OllamaAdapter(...)  # single existing model client
  ├── virl = VisionInferenceReliabilityLayer(model_id, timeout_seconds)
  ├── reliability_policy = ReliabilityPolicy(
  │       max_retries=config.models.ollama.retries,
  │       inference_timeout_seconds=config.models.ollama.timeout_seconds,
  │       overall_deadline_seconds=config.models.ollama.timeout_seconds)
  ├── adapter = ReliableVisionAdapter(underlying_adapter, virl, reliability_policy)
  ├── adapters = {"ollama": adapter}
  ├── task_router = PolicyTaskRouter(adapters, ...)
  ├── image_service = ImageAnalysisService(task_router, normalizer, adapters, cache)
  └── orchestrator = DefaultVisualReasoningOrchestrator(...)
        ├── create_default_app()  → REST routes use this graph
        └── build_default_server() → MCP ToolRegistry uses this graph
```

`ReliableVisionAdapter` subclasses `VisionModelAdapter` and **delegates**
`capabilities()`, `cache_identity()`, `health_check()`, `analyze_video()`, and
`close()` unchanged to the underlying adapter. Only `analyze_image()` is wrapped.
The wrapper holds no per-request mutable state; all attempt counters, deadlines,
and diagnostics are locals inside the call, so one instance is reusable across
sequential and concurrent requests.

Configuration is read from existing `config.models.ollama.retries` and
`config.models.ollama.timeout_seconds`; no new config schema, environment
variables, or dependencies were introduced. (See `C1_3_RELIABILITY_POLICY.md`.)

---

## 4. Failure classification, retries, deadline, cancellation

`classify_exception()` maps exceptions to existing Phase A `ERROR_REGISTRY`
codes plus the two mapper-only codes (`FILE_NOT_FOUND`, `INVALID_ARGUMENT`)
without copying any raw exception text:

| Exception / code | VIRL outcome | Retryable |
|---|---|---|
| `MODEL_TIMEOUT`, `httpx.TimeoutException`, HTTP 408 | `FAILED_TIMEOUT` | Yes (bounded) |
| `ADAPTER_UNAVAILABLE`, `MODEL_UNAVAILABLE`, `RATE_LIMITED`, `httpx.RequestError`, HTTP 429 / 5xx | `FAILED_TRANSPORT` | Yes (bounded) |
| HTTP 4xx except 408/429 → `ADAPTER_UNAVAILABLE` | `FAILED_MODEL` | No |
| `CANCELLED` | `CANCELLED` | No |
| `MODEL_NOT_CONFIGURED`, `TASK_UNSUPPORTED`, `MODEL_OUT_OF_MEMORY`, `RESOURCE_LIMIT`, `INTERNAL_ERROR` | `FAILED_MODEL` | No |
| `MEDIA_INVALID`, `PATH_NOT_ALLOWED`, `OUTPUT_SCHEMA_INVALID`, `INVALID_ARGUMENT`, `FILE_NOT_FOUND` | `FAILED_SCHEMA` | No |

Retry allowlist: `RETRYABLE_OUTCOMES = {FAILED_TRANSPORT, FAILED_TIMEOUT,
FAILED_EMPTY_RESPONSE}` **and** `RETRYABLE_ERROR_CODES =
{ADAPTER_UNAVAILABLE, MODEL_TIMEOUT, MODEL_UNAVAILABLE, RATE_LIMITED}`.
Everything else — schema failures, configuration/resource exhaustion, permanent
4xx responses, and cancellation — fails on the first attempt.

`ReliabilityPolicy` clamps `max_retries` to `0..3`, `backoff_base_seconds >= 0`,
`backoff_max_seconds` to `0..5`, and timeouts to `>= 0.001`. Backoff is bounded
exponential (`base * 2^(retry-1)`, capped). The overall deadline
(`time.monotonic()`) is checked before each attempt, before backoff, and after
each failure; a retry is never scheduled when the deadline is already hit, and
the original failure code/outcome is preserved when the deadline stops retries
(`recovery_outcome="deadline_exceeded"`).

Caller-side cancellation is checked via the optional
`policy.cancellation_check` callback before each attempt, and
`asyncio.CancelledError` / `KeyboardInterrupt` / `SystemExit` from the adapter
are re-raised without retry. **In-flight synchronous `httpx.Client.post` cannot
be interrupted**; no simulation or false claim of mid-call cancellation is made.
Diagnostics explicitly report `cancellation_supported=False`.

---

## 5. Response validation and evidence integrity

- The existing `ClaimExtractor.extract()` in `virl.py` intentionally tolerates
  free text and coerces malformed claim fields into strings, so it never emits
  `FAILED_SCHEMA` on ordinary string responses. C1.3 adds
  `_structured_response_error()` at the boundary: JSON-looking output
  (`{...}` / `[...]`) that is malformed JSON, non-object JSON, missing both
  `summary` and `claims`, or has invalid `summary`/`claims`/`statement` fields
  fails closed with `FAILED_SCHEMA` and `OUTPUT_SCHEMA_INVALID`. Ordinary prose
  remains unaffected.
- Empty responses (`FAILED_EMPTY_RESPONSE`) receive one bounded retry; schema
  failures are permanent and never retried.
- VIRL `claims`, `claim_count`, and `schema_valid` remain **diagnostics only**
  (`source="model"`, `status="model_inferred"`). Extracted claims are never
  promoted into `ModelObservation.findings`/`evidence` or public API keys. The
  original `ModelObservation` object is returned unchanged on success, so
  model-generated vs measured evidence distinction, evidence identity, Phase B
  validation, ERROR-level exclusion, WARNING-level eligibility, and partial
  results are preserved.
- `VIRL.build_request()` previously received an asset with no `sha256` and
  called `f.read()` on the whole file. `_asset_for_request()` now computes a
  chunked (1 MiB) sha256 on a `dataclasses.replace()` copy for VIRL provenance
  only; the `MediaAsset` handed to the provider adapter is untouched.

---

## 6. Structured safe diagnostics

Every attempt emits an `InferenceDiagnostics` record via `logger.info(
"uvie.virl_inference %s", diagnostics.to_dict())` and an optional
`on_diagnostics` callback (fail-safe; callback exceptions cannot break
inference). Fields are bounded and curated:

`model_id`, `outcome`, `duration_ms`, `timeout_occurred`, `retry_count`,
`attempts`, `failure_category`, `recovery_outcome`, `deadline_exceeded`,
`cancellation_supported`, `claim_count`, `schema_valid`.

No API keys, credentials, raw exception messages, model output, image payloads,
file paths, or source names are logged. `VIRLInferenceError` preserves the
original taxonomy `code`, `retryable` flag, and the curated registry message
(`"The supplied input was not found."` / `"The supplied input is invalid."` for
mapper-only codes). Public result contracts are unchanged; diagnostics use a
protected log/callback channel rather than new response keys.

---

## 7. Compatibility summary

- 35 new tests were added; 700 existing tests at C1.2 end remain intact and
  pass (735 total).
- Direct `ImageAnalysisService` / `ToolRegistry` / `create_app()` dependency
  injection with plain, unwrapped adapters continues to work.
- REST and MCP both obtain the exact same `ReliableVisionAdapter` and
  `OllamaAdapter` instances through `build_default_dependencies()` and both map
  `VIRLInferenceError` to the same curated error codes.
- Full details in `C1_3_BACKWARD_COMPATIBILITY_REPORT.md`.

---

*Document: C1_3_VIRL_IMPLEMENTATION_REPORT.md*
