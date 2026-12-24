# C1.3 — Remaining Limitations

**Document:** UVIE 2.2.1 Phase C1.3 — Remaining Limitations and Deferred Work  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**C1.3 Status:** PASS WITH LIMITATIONS (scope-limited, by design)

---

## 1. Scope boundary (explicit exclusions, not started)

| # | Deferred item | Planned stage | Rationale |
|---|---|---|---|
| L-1 | Production provenance capture (`Provenance` / `ProvenanceRecord` on REST and MCP responses) | C1.4 | Explicit C1.3 exclusion; C1.3 only computes a chunked sha256 for the existing VIRL request, no new provenance response data. |
| L-2 | `uvie_analyze_pdf` handler extraction from `tools.py` | C1.5 | Explicit C1.3 exclusion. |
| L-3 | Typed fusion output migration (`FusedEvidence` dict → typed response) | C1.5/C1.6 | Public response shapes must stay byte-compatible. |
| L-4 | Spatial / semantic / temporal conflict detection | C1.6 | Requires authoritative typed relationships first. |
| L-5 | `JobQueue` reliability hardening and temp-file crash recovery | C1.6 | Out of C1.3 scope; unchanged. |
| L-6 | REST/MCP redesign (compare/audit/tile/PDF REST endpoints, MCP tool redesign) | Post-C1.x | Explicit C1.3 exclusion. |
| L-7 | Database schema changes | Post-C1.x | Out of scope; UVIE remains file/config-based. |
| L-8 | Migrating the five legacy REST analysis endpoints onto the orchestrator | Future versioned API change | Would change existing response keys. |
| L-9 | Wrapping `/v1/analyze/video` in `{status, result}` | Future versioned API change | Breaks existing response keys and `test_api_routes.py`. |

Earlier C1.1/C1.2 deferrals remain open except C1.1 L-1 (REST wiring, addressed
in C1.2) and C1.2 L-1 (VIRL production wiring, addressed in C1.3).

---

## 2. In-flight cancellation is not supported

The single underlying `OllamaAdapter` performs a **synchronous**
`httpx.Client.post()` call. `ReliableVisionAdapter` prevents new attempts via
`policy.cancellation_check`, respects `asyncio.CancelledError` /
`KeyboardInterrupt` / `SystemExit` raised by the adapter, and enforces the
overall deadline between attempts — but it **cannot interrupt an already
in-flight HTTP request**. Diagnostics honestly report
`cancellation_supported=False` on every record. True mid-call cancellation
would require replacing or refactoring the synchronous client (out of C1.3
scope).

---

## 3. Deadline granularity and provider timeout coupling

- `overall_deadline_seconds` and `inference_timeout_seconds` both come from the
  existing `config.models.ollama.timeout_seconds`. There is no separate
  per-attempt timeout distinct from the overall deadline; a single slow
  provider call can exceed the deadline by up to its own duration.
- Backoff checks prevent scheduling a retry that would start past the deadline,
  but cannot shorten an active provider call.
- `config.models.ollama.retries` is clamped to `0..3`; callers requesting more
  get at most 3 retries (4 attempts).

---

## 4. Response validation is narrow and diagnostic-only

- `_structured_response_error()` fails closed only on JSON-looking responses
  (`{...}` / `[...]`). Free-form prose is intentionally accepted as valid
  observation text and cannot be schema-validated further without changing the
  existing `ClaimExtractor` contract.
- Extracted VIRL `claims` remain **unverified model-generated diagnostics**
  (`source="model"`, `status="model_inferred"`). They are never promoted into
  `ModelObservation.findings`/`evidence`, never fused as measured evidence, and
  never added to public result keys.
- Production provenance capture (C1.4) is still required before claims or
  evidence can be traced end-to-end in REST/MCP responses.

---

## 5. Inherited orchestrator and observability gaps

- `VisualReasoningOrchestrator` still exposes two distinct entry points
  (`reason()` and `reason_perception()`); unifying them is a breaking API
  change deferred to a versioned release (C1.1 L-2 / C1.2 L-2).
- `DefaultResultNormalizer` still sets `Status.COMPLETED` on successful
  observations; VIRL outcomes are reported through protected logging
  (`uvie.virl_inference`) and the optional `on_diagnostics` callback, not in
  public result payloads.
- Diagnostics have no aggregation sink (metrics/Prometheus), no persistent
  log store, and no external alerting; a caller must attach `on_diagnostics`
  or consume the logger.
- No live Ollama server / real model integration test was run: integration
  coverage uses the real `OllamaAdapter` with `httpx.MockTransport`, which
  validates HTTP status/JSON behavior but not real model output quality or
  live connection behavior.
- The `RATE_LIMITED` retry allowlist treats HTTP 429 conservatively with
  bounded exponential backoff (no `Retry-After` header parsing).

---

## 6. Resource and concurrency notes

- One `ReliableVisionAdapter` and one `OllamaAdapter` are constructed per
  `build_default_dependencies()`; no global mutable state, no new heavyweight
  dependencies, no new background tasks, no second inference engine, and no
  duplicate retry policy.
- The wrapper holds no per-request mutable state (all counters/deadlines are
  locals); `VIRL.build_request()` receives a copy with a chunked sha256 so no
  whole-file `f.read()` occurs.
- Existing concurrency limits, `_call_lock` serialization, cache behavior, and
  the resource gate are unchanged.

---

## 7. Verification caveat (environment memory pressure)

One intermediate full `pytest -q` run failed 10 PDF-related tests while health
measured **768 MB free / 7884 MB (90.3% used)**,
`VERDICT: CRITICAL - free RAM < 1000 MB` (21:13:49). The same failure class
emitted `RAM_INSUFFICIENT: CRITICAL: only 953 MB free of 7884 MB ...` in the
C1.2 validation run. The affected tests passed individually and in the focused
20-file suite (438 passed), and the final full suite passed **735 / 735,
3 warnings** at ~1419 MB free. No source workaround was applied and no heavy
jobs were run in parallel. See `C1_3_TEST_AND_VALIDATION_REPORT.md` §4.

---

*Document: C1_3_REMAINING_LIMITATIONS.md*
