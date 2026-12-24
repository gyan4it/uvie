# C1.2 — Remaining Limitations

**Document:** UVIE 2.2.1 Phase C1.2 — Remaining Limitations and Deferred Work  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**C1.2 Status:** PASS WITH LIMITATIONS (scope-limited, by design)

---

## 1. Scope boundary (explicit exclusions, not started)

| # | Deferred item | Planned stage | Rationale |
|---|---|---|---|
| L-1 | VIRL production integration on orchestrator VLM path | C1.3 | Explicit C1.2 exclusion; requires separate validation. |
| L-2 | Production provenance capture (`Provenance` / `ProvenanceRecord` on REST and MCP responses) | C1.4 | Explicit C1.2 exclusion; no provenance is fabricated in C1.2. |
| L-3 | `uvie_analyze_pdf` handler extraction from `tools.py` | C1.5 | Explicit C1.2 exclusion; per-page perception already routes through orchestrator (C1.1). |
| L-4 | Typed fusion output migration (`FusedEvidence` dict → typed response) | C1.5/C1.6 | Public response shapes must stay byte-compatible in C1.2. |
| L-5 | Spatial / semantic / temporal conflict detection | C1.6 | Requires authoritative typed relationships first. |
| L-6 | `JobQueue` reliability hardening and temp-file crash recovery | C1.6 | Out of C1.2 scope; unchanged. |
| L-7 | Database schema changes | Post-C1.x | Out of scope; UVIE remains file/config-based. |
| L-8 | MCP tool redesign and compare/audit/tile/PDF REST endpoints | Post-C1.x | Explicit C1.2 exclusion. |
| L-9 | Migrating the five legacy REST analysis endpoints onto the orchestrator | Future versioned API change | Would change existing response keys; see `C1_2_BACKWARD_COMPATIBILITY_REPORT.md`. |
| L-10 | Wrapping `/v1/analyze/video` in `{status, result}` | Future versioned API change | Breaks existing response keys and `test_api_routes.py`; deliberately preserved. |

C1.1's remaining deferrals (L-2 through L-9 in `C1_1_REMAINING_LIMITATIONS.md`)
remain open; C1.1 L-1 (REST wiring) is now addressed by C1.2.

---

## 2. Orchestrator contract limitation (inherited from C1.1)

`VisualReasoningOrchestrator` still exposes two distinct entry points:

- `reason(question, asset, capabilities)` → compound reasoning dict (used by
  `POST /v1/analyze/visual_question`).
- `reason_perception(asset, question, options, ...)` →
  `(perception_v2_0, legacy AnalysisResult | None)` (used by
  `POST /v1/perceive` and MCP perception tools).

Unifying them requires breaking response contracts and is deferred to a
versioned API change. C1.2 preserves the separation and tests that each
endpoint calls the correct method.

---

## 3. Error mapping and observability gaps

- `_UNREGISTERED_SAFE_ERRORS` in `routes.py` curates `FILE_NOT_FOUND` and
  `INVALID_ARGUMENT` locally because they are produced by the shared MCP
  exception mapper but are not in the Phase A `ERROR_REGISTRY`. Modifying
  `domain/errors.py` was avoided to preserve Phase A contracts; a later phase
  may wish to register them canonically.
- REST logs only `code`, HTTP status, and exception class name at `WARNING`
  level (no exception message, stack trace, or path) to keep logs safe. This
  limits root-cause diagnosis of unexpected 500s from logs alone.
- No structured diagnostics are emitted when `graph=None` or `fusion=None`
  due to best-effort `try/except` inside the orchestrator (inherited from C1.1).

---

## 4. Resource and reliability notes

- One `DefaultVisualReasoningOrchestrator` and one `PolicyTaskRouter` are built
  per `create_default_app()` / `build_default_server()`; no global mutable state,
  no new heavyweight dependencies, no background workers, no added model
  initialization.
- Concurrency limits, `_call_lock` serialization, timeout settings, cache
  behavior, and the resource gate are unchanged.
- Partial results remain best-effort: capability failures do not remove valid
  evidence, and no unsupported certainty is asserted.

---

## 5. Verification caveat (environment memory pressure)

An intermediate `pytest -q` run failed 31 PDF-related tests with
`RAM_INSUFFICIENT` (`only 953 MB free of 7884 MB`) from the existing resource
gate, and a diagnostic script reproduced that exact gate response. Health
measurement at 20:46 showed 1347 MB free / 7884 MB (`CAUTION - free RAM < 1500 MB`).
This matches the transient failure pattern recorded in
`C1_1_REMAINING_LIMITATIONS.md`; it is host memory pressure, not a C1.2 code
regression. After the threshold was cleared, the final full-suite run was
700 passed / 3 warnings. No source workaround was applied and no heavy jobs
were run in parallel.

---

*Document: C1_2_REMAINING_LIMITATIONS.md*
