# C1.1 — Remaining Limitations

**Document:** UVIE 2.2.1 Phase C1.1 — Remaining Limitations and Deferred Work  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**C1.1 Status:** PASS WITH LIMITATIONS (scope-limited, by design)

---

## 1. Scope boundary

C1.1 wires the canonical orchestrator into MCP only. The items below are
intentional exclusions from C1.1, recorded here so they are not mistaken for
completed work or silently dropped.

| # | Limitation / deferred item | Planned stage | Rationale |
|---|---|---|---|
| L-1 | REST API still uses `_FakeTaskRouter`, has no `/v1/perceive` or `/v1/analyze/visual_question`, and lacks full error mapping | C1.2 | Explicit C1.1 exclusion; REST contracts are separate from MCP. |
| L-2 | VIRL remains on its existing production path, not wired to the orchestrator | C1.3 | Explicit C1.1 exclusion; requires separate validation. |
| L-3 | Production provenance capture is not populated (no `Provenance` / `ProvenanceRecord` emitted on MCP responses) | C1.4 | Explicit C1.1 exclusion; no provenance is fabricated in C1.1. |
| L-4 | `uvie_analyze_pdf` handler not extracted from `tools.py`; it still routes per-page perception through `_run_unified_pipeline` | C1.5 | Per-page routing already delegates to the orchestrator; handler extraction deferred. |
| L-5 | Fusion output remains the v2.0 dict (`FusedEvidence.to_dict()`); typed fusion output migration not performed | C1.5/C1.6 | Preserving exact MCP response shape is mandatory in C1.1. |
| L-6 | Semantic/temporal conflict detection not implemented | C1.6 | Requires Phase B typed relationships to be authoritative first. |
| L-7 | `JobQueue` reliability hardening not addressed | C1.6 | Out of C1.1 scope; no queue behavior changed. |
| L-8 | `_legacy_run_unified_pipeline` remains in `tools.py` as `orchestrator=None` fallback | Post-C1.1 (separate authorization) | Required by backward-compatibility condition; parity tests now exist to support future removal. |
| L-9 | Typed `EvidenceRelation` construction in `PerceptionGraph` remains deferred; graph still built by `build_perception_graph(pr)` | C1.4+ | Phase B relationship type exists; migration is additive and separate. |

---

## 2. Orchestrator contract limitation

`DefaultVisualReasoningOrchestrator` now exposes two contracts:

- `reason(question, asset, capabilities)` — compound reasoning response (unchanged
  from Phase B6).
- `reason_perception(asset, question, options, ...)` — v2.0 perception tuple
  `(perception_dict, legacy_analysis_result | None)`, newly moved from the MCP
  transport.

These two entry points are **not unified** in C1.1. Unifying them requires
changing response contracts (forbidden in C1.1) and is deferred to a later
stage with explicit API versioning.

---

## 3. Resource and reliability notes

- No new heavyweight dependencies, model instances, background threads, or
  paid API calls were introduced.
- One `OpenCVLayoutAnalyzer` instance is constructed in `build_default_server()`
  and shared via `LayoutAnalysisService`; per-tile local geometry still
  instantiates `OpenCVLayoutAnalyzer()` per crop to match legacy measured tile
  boxes exactly (tile crops are short-lived and CPU-only).
- `ToolRegistry._call_lock` continues to serialize tool dispatch, preserving the
  single VLM worker constraint on this 8 GB CPU-only host.
- Capability failures (layout, color, OCR, VLM) remain best-effort, matching
  legacy partial-result behavior. No silent certainty is asserted when a
  channel fails.
- Best-effort `try/except` around typed graph and fusion construction sets
  `graph=None` / `fusion=None` on unexpected internal errors instead of
  crashing the perception response — this matches the legacy tolerance envelope
  and is a known observability gap (no structured diagnostic is emitted on
  those paths).

---

## 4. Verification caveat

An earlier transient `pytest -q` run reported 24 failures / 629 passes before
any C1.1 source changes; subsequent baseline and post-C1.1 runs were clean
(653 baseline; 672 after C1.1 including 19 new tests). No C1.1 change has been
made to address that transient failure because it was not reproducible; it is
recorded here for transparency.

---

*Document: C1_1_REMAINING_LIMITATIONS.md*
