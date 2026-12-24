# C1.3 — Backward Compatibility Report

**Document:** UVIE 2.2.1 Phase C1.3 — Backward Compatibility Assessment  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged)

---

## 1. Summary

C1.3 is **additive at the implementation boundary** and introduces no public
schema change. All 700 tests passing at C1.2 end still pass, plus 35 new C1.3
tests (735 total). One `ReliableVisionAdapter` wraps the single existing
`OllamaAdapter` inside `build_default_dependencies()`; consumers of the
dependency graph receive the same `VisionModelAdapter` protocol with the same
behavior on success.

---

## 2. Preserved contracts

| Contract | Status |
|---|---|
| `VisionModelAdapter` interface (`capabilities`, `analyze_image`, `analyze_video`, `cache_identity`, `health_check`, `close`) | `ReliableVisionAdapter` subclasses the port and delegates all methods except `analyze_image`; return types unchanged. |
| `ModelObservation` returned on successful `analyze_image()` | Returned **unchanged** — no injected findings, evidence, claims, or new fields. |
| `ImageAnalysisService.analyze()` caching and normalizer behavior | Unchanged; `cache_identity()` delegated to `OllamaAdapter`, preserving cache keys. |
| REST routes, paths, request schemas, response keys, HTTP status codes | Unchanged; all C1.2 endpoints and error mappings preserved. |
| MCP tool names, arguments, response shapes, `_map_exception()` behavior | Unchanged; `VIRLInferenceError` carries `code` and `retryable` so `_map_exception()` emits the existing `{status, error: {code, message, retryable}}` shape. |
| Phase A `ERROR_REGISTRY` and error codes | Unchanged; mapper-only `FILE_NOT_FOUND` / `INVALID_ARGUMENT` preserved verbatim for MCP/REST compatibility. |
| Phase B evidence identity, provenance, validation, relationships, fusion | Untouched; extracted VIRL claims are diagnostics only, never promoted to trusted evidence. |
| C1.1 `VisualReasoningOrchestrator` (`reason()`, `reason_perception()`) | Unchanged; C1.3 works through the same shared orchestrator graph. |
| `UvieConfig` schema | Unchanged; uses existing `models.ollama.retries` and `models.ollama.timeout_seconds`. |
| Direct DI with unwrapped/ad-hoc adapters | Preserved — proven by `test_existing_dependency_injection_still_works_without_virl_wrapper` and existing test suites. |

---

## 3. Observable behavior differences (intentional)

1. **Transient provider failures now retry once by default** (configurable
   `config.models.ollama.retries`, clamped 0..3) with bounded exponential
   backoff and an overall deadline equal to the configured timeout. Previously
   a single failure propagated immediately. Callers that depended on immediate
   failure now see a bounded delay before the same curated error code.
2. **Malformed structured JSON-looking model output now fails closed** with
   `OUTPUT_SCHEMA_INVALID` (VIRL `FAILED_SCHEMA`) instead of being coerced into
   a permissive observation by `ClaimExtractor`. Ordinary prose responses are
   unaffected.
3. **Structured safe diagnostics are emitted** at `INFO` on the
   `uvie.application.inference_reliability` logger (and via an optional
   `on_diagnostics` callback). No new response keys, log dependencies, or
   credential/path/payload strings are introduced.
4. **VIRL provenance requests use a chunked sha256** on a `MediaAsset` copy
   rather than reading a whole file into memory; the `MediaAsset` passed to the
   provider adapter is unchanged.
5. `DefaultDependencies` gained three additive, read-only attributes:
   `underlying_adapter`, `virl`, `reliability_policy`. Existing attributes
   (`adapter`, `adapters`, `task_router`, services, `orchestrator`) keep their
   names and types (`adapter` is still a `VisionModelAdapter`).

---

## 4. Error code parity across transports

| Failure | VIRL outcome | Public code | REST | MCP |
|---|---|---|---|---|
| Provider timeout | `FAILED_TIMEOUT` | `MODEL_TIMEOUT` | 504 | `error.retryable=True` |
| Provider unavailable / 5xx | `FAILED_TRANSPORT` | `ADAPTER_UNAVAILABLE` / `MODEL_UNAVAILABLE` | 503 | `error.retryable` from registry (`True`) |
| Rate limited (429) | `FAILED_TRANSPORT` | `RATE_LIMITED` | 429 | `error.retryable=True` |
| Permanent 4xx (not 408/429) | `FAILED_MODEL` | `ADAPTER_UNAVAILABLE` | 503 | `error.retryable` from registry (`True`) |
| Empty response after retry | `FAILED_EMPTY_RESPONSE` | `OUTPUT_SCHEMA_INVALID` | 422 | `error.retryable=False` |
| Malformed structured response | `FAILED_SCHEMA` | `OUTPUT_SCHEMA_INVALID` | 422 | `error.retryable=False` |
| Cancellation | `CANCELLED` | `CANCELLED` | 500 (existing fallback) | `error.retryable=False`; not retried |
| Resource exhaustion | `FAILED_MODEL` | `RESOURCE_LIMIT` / `MODEL_OUT_OF_MEMORY` | 503 / 500 | `error.retryable=False`; not retried |

`VIRLInferenceError` uses the curated registry message (never raw exception
text), so no previously hidden internal detail leaks into REST or MCP.

---

## 5. Validation evidence

- Full suite: **735 passed, 3 warnings**; no regressions from the 700-test C1.2 baseline.
- Focused compatibility suites: 131 passed (C1.3/MCP/REST/VIRL/API) and 438 passed
  (including Phase A/B1–B6, PDF deadline/concurrency, retry, ollama adapter,
  contracts).
- `ruff check src tests`, `ruff format --check src tests`, and `mypy src` clean.

---

*Document: C1_3_BACKWARD_COMPATIBILITY_REPORT.md*
