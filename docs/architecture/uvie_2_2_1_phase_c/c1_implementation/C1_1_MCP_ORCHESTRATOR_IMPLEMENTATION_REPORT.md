# C1.1 — MCP Orchestrator Implementation Report

**Document:** UVIE 2.2.1 Phase C1.1 — MCP Orchestrator Wiring  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51` (unchanged; no commits made)  
**Status:** PASS WITH LIMITATIONS (validation recorded in `C1_1_TEST_AND_VALIDATION_REPORT.md`)

---

## 1. Objective and scope

Integrate the existing `VisualReasoningOrchestrator` into the MCP server as the
canonical application-level orchestration entry point for `uvie_analyze_image`
and `uvie_perceive` (and, transitively, the per-page perception calls made by
`uvie_analyze_pdf`), while preserving all existing MCP tool names, input
schemas, response structures, path security, and error mapping.

Explicitly excluded: REST integration, `_FakeTaskRouter` replacement, VIRL
production wiring, production provenance capture, PDF handler extraction,
typed fusion output migration, semantic/temporal conflict detection,
JobQueue changes, C1.2–C1.6.

---

## 2. Architectural finding that shaped the implementation

Inspection of the actual source code showed that the two orchestration
contracts are **not interchangeable**:

| Contract | Return shape | Used by |
|---|---|---|
| `DefaultVisualReasoningOrchestrator.reason(question, asset, capabilities)` | `{status, question, answer, measured_facts, extracted_text, model_interpretation, evidence, eligible_evidence_count, excluded_evidence_count, validation_results, fusion, limitations, capabilities_used}` | Compound reasoning (Phase B6 tests only; not wired in production) |
| `ToolRegistry._run_unified_pipeline(...)` | `(perception_dict_v2_0, legacy AnalysisResult | None)` | `uvie_analyze_image`, `uvie_perceive`, `uvie_analyze_pdf` per-page perception |

Substituting `reason()` directly into the MCP handlers would have removed
`regions`, `text_blocks`, `measurements`, `relationships`, `claims`, `graph`,
`vlm`, `fusion`, and all legacy `AnalysisResult` keys — a breaking public API
change, explicitly prohibited by C1.1 §5 and by the C1 design review
conditions.

**Resolution (documented architectural decision; see ADR-C1.1-01):** extend
`DefaultVisualReasoningOrchestrator` with `reason_perception(...)`, moving the
canonical v2.0 unified perception pipeline from the MCP transport into the
application layer. `reason()` is unchanged. MCP transports now call the
orchestrator exclusively in production; they retain only path resolution,
tool dispatch, and serialization.

---

## 3. Files modified

| File | Change |
|---|---|
| `src/uvie/application/visual_reasoning_service.py` | Added `VisualReasoningOrchestrator` Protocol; added `DefaultVisualReasoningOrchestrator.reason_perception()` and `_make_tile_analyzer()`; added `_build_perception_analyze_request()` and `_tiled_legacy_result()` helpers; applied `EvidenceValidator` before `EvidenceFusion` so ERROR-level evidence is excluded from fusion while WARNING-level evidence remains eligible. |
| `src/uvie/adapters/mcp/tools.py` | `ToolRegistry.__init__` accepts optional `orchestrator`; `_run_unified_pipeline()` is now a thin router to `orchestrator.reason_perception()` with `_legacy_run_unified_pipeline()` retained as the compatibility fallback; imported `_tiled_legacy_result` from the application layer (removed duplicate definition). |
| `src/uvie/adapters/mcp/server.py` | `UvieMCPServer.__init__` accepts optional `orchestrator` and passes it to `ToolRegistry`; `build_default_server()` constructs one shared `LayoutAnalysisService(OpenCVLayoutAnalyzer())` and one shared `DefaultVisualReasoningOrchestrator` from the existing service instances. |

No other source files, existing tests, dependencies, schemas, or Git state were changed.

---

## 4. Dependency construction and injection

`build_default_server()` now builds the dependency graph once:

```text
OllamaAdapter → PolicyTaskRouter → ImageAnalysisService (cache)
PillowColorAnalyzer → ColorAnalysisService
TesseractOCRAdapter(preprocess="adaptive") → DocumentAnalysisService
OpenCVVideoProcessor → VideoAnalysisService
OpenCVLayoutAnalyzer → LayoutAnalysisService

DefaultVisualReasoningOrchestrator(
    image_service, color_service, document_service,
    layout_service, video_service
)   ← single instance, shared
        │
        └── UvieMCPServer(orchestrator=...) → ToolRegistry(orchestrator=...)
```

- All services injected into the orchestrator are the **same instances**
  injected into `ToolRegistry` — no duplicate service or model construction.
- The orchestrator is created once at server build time. No global mutable
  state is introduced.
- No circular imports: the MCP adapter imports the application-layer Protocol;
  the application layer has no MCP imports.

---

## 5. MCP tool integration

| Tool | Execution path (production) | Public contract |
|---|---|---|
| `uvie_analyze_image` | `ToolRegistry._handle_analyze_image` → `_run_unified_pipeline` → `orchestrator.reason_perception` | Unchanged (`{status, result: {..., perception: {...}}}`) |
| `uvie_perceive` | `ToolRegistry._handle_perceive` → `_run_unified_pipeline` → `orchestrator.reason_perception` | Unchanged (`{status, result: perception_v2_0}`) |
| `uvie_analyze_pdf` (per-page perception) | `_handle_analyze_pdf` → `_run_unified_pipeline` → `orchestrator.reason_perception` | Unchanged (PDF handler not extracted in C1.1) |
| All other 8 tools | Unchanged | Unchanged |

`ToolRegistry._call_lock` continues to serialize tool execution (single VLM
worker constraint). No concurrency expansion, no retries on expensive or
non-idempotent operations.

---

## 6. Evidence lifecycle in the orchestrated perception path

1. Request intake and allowed-root path resolution — **transport** (`ToolRegistry`).
2. Evidence acquisition (layout, colors, OCR, tiling plan, VLM / tiled VLM) —
   **orchestrator**, using injected services; each capability remains best-effort.
3. Evidence identity assignment — already present on domain objects
   (`Finding`/`Evidence` UUIDs preserved; `str_id` boundary convenience).
4. Provenance capture — not populated in production yet (C1.4 scope; no
   provenance is fabricated in C1.1).
5. Conversion / diagnostics — typed `PerceptionResult` constructed from the
   collected evidence.
6. Typed relationships in `PerceptionGraph` — `build_perception_graph(pr)` as
   before; typed `EvidenceRelation` construction remains deferred.
7. Evidence validation — `EvidenceValidator().validate_collection()` on typed
   regions, text blocks, claims, and measurements.
8. Fusion eligibility — ERROR-level evidence excluded from fusion inputs;
   WARNING-level evidence retained.
9. Evidence fusion — `EvidenceFusion().fuse(...).to_dict()` (B6 contract;
   conflicts surfaced, no unsupported certainty).
10. Orchestrated reasoning — perception dict + optional legacy `AnalysisResult`
    returned to transport.
11. Response serialization — **transport** (`json.dumps(..., default=str)` in
    `UvieMCPServer.call_tool`).

Partial results are preserved: failure of one capability does not discard the
others, and `perception["status"]` stays `"completed"` with the missing channel
absent from `measurements` (matching legacy behavior).

---

## 7. Legacy pipeline status

`_run_unified_pipeline` is **retained** as the routing boundary and
`_legacy_run_unified_pipeline` is retained verbatim as the compatibility
fallback used only when `orchestrator is None`. Production wiring always
supplies an orchestrator, so the legacy body is never the normal execution
path. It will be removed only after parity is demonstrated (parity tests are
included in C1.1) and removal is separately authorized.

---

## 8. New tests

`tests/unit/test_c1_1_mcp_orchestrator_wiring.py` — 19 focused tests covering
dependency construction/injection, `uvie_analyze_image` and `uvie_perceive`
delegation, `None` fallback, exact output parity (normalized only for per-run
UUIDs and wall-clock timings) for `uvie_analyze_image`, `uvie_perceive`, tiled
analysis, and PDF per-page routing, tool list/schema stability, MCP
serialization of domain objects, Phase B ERROR-evidence exclusion, path
security, safe exception mapping, partial results, and invalid `vlm_policy`.

---

*Document: C1_1_MCP_ORCHESTRATOR_IMPLEMENTATION_REPORT.md*
