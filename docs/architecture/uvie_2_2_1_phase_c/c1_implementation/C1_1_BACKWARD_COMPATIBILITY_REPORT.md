# C1.1 — Backward Compatibility Report

**Document:** UVIE 2.2.1 Phase C1.1 — Backward Compatibility Assessment  
**Date:** 2026-12-24  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Scope:** MCP transport only (C1.1); REST, VIRL, and JobQueue untouched.

---

## 1. Compatibility contract

C1.1 must satisfy the following mandatory constraints:

| # | Constraint | Status | Evidence |
|---|---|---|---|
| 1 | MCP tool names unchanged | **PASS** | `test_tool_names_and_input_schemas_unchanged` asserts exactly 11 tool names. |
| 2 | MCP input schemas unchanged | **PASS** | Same test asserts `type == "object"` and `required` present on every tool; no handler argument schema was modified. |
| 3 | MCP response structures unchanged | **PASS** | Exact parity tests for `uvie_analyze_image`, `uvie_perceive`, tiled analysis, and PDF per-page perception. |
| 4 | Enforced path security unchanged | **PASS** | `_resolve_allowed_source` runs before orchestrator dispatch; `test_invalid_path_rejected_before_orchestrator_call` asserts `PATH_NOT_ALLOWED` with zero orchestrator calls. |
| 5 | Callers without injected orchestrator continue working | **PASS** | `ToolRegistry` and `UvieMCPServer` both default `orchestrator=None`; `_legacy_run_unified_pipeline` is the fallback; `test_legacy_fallback_when_orchestrator_is_none`. |
| 6 | No duplicate production orchestration paths | **PASS** | `build_default_server()` constructs one shared `DefaultVisualReasoningOrchestrator`; `_run_unified_pipeline` routes to it in production. |
| 7 | No fabricated provenance | **PASS** | No provenance fields are populated or invented in C1.1 (`Provenance` generation remains C1.4). |
| 8 | Error mapping unchanged and non-leaking | **PASS** | `_map_exception` unchanged; `test_orchestrator_exceptions_are_mapped_safely` and `test_error_mapping_helper_unchanged`. |

---

## 2. Exact-shape preservation

The critical compatibility risk identified during design was the mismatch between
`DefaultVisualReasoningOrchestrator.reason()` (compound reasoning response) and
the v2.0 perception dict + legacy `AnalysisResult` produced by the previous MCP
pipeline. C1.1 resolved this by adding `reason_perception()` to the orchestrator
instead of swapping in `reason()`.

Preserved keys (verified by deep equality parity tests after normalizing only
per-run UUIDs and wall-clock `timing_ms` / `inference_ms` / `total_ms`):

- `uvie_analyze_image`: `status`, `result` including legacy `AnalysisResult` keys
  (`request_id`, `api_version`, `summary`, `findings`, `evidence`, `measurements`,
  `limitations`, `model`, `timing_ms`), the `detail`/`include_colors` adjustments,
  and the nested `perception` dict with its 13 fixed keys.
- `uvie_perceive`: `{"status": "completed", "result": perception_v2_0}`.
- `uvie_analyze_pdf`: per-page perception results obtained via the same
  `_run_unified_pipeline` routing boundary; PDF handler itself is unchanged.

Serialization continues to use `UvieMCPServer.call_tool`'s
`json.dumps(..., default=str)`, so domain UUIDs, enums, and dataclasses remain
JSON-safe (`test_serialization_of_domain_objects_through_mcp_mechanism`).

---

## 3. Compatibility of direct constructor callers

Both constructors gained one **optional keyword** parameter at the end; all
existing positional and keyword calls remain valid:

```python
ToolRegistry(image_service, color_service, document_service, allowed_roots)
ToolRegistry(..., video_service=video_service)
UvieMCPServer(image_service, color_service, document_service, allowed_roots)
UvieMCPServer(..., video_service=video_service)
```

`build_default_server()` keeps its zero-argument signature and return type.

---

## 4. Preserved Phase B decisions

All 12 Phase B decisions remain intact:

- UUID internal IDs; `str_id` boundary convenience (`EvidenceValidator` reads
  both).
- `EvidenceEnvelope` remains non-canonical.
- `AnalysisResult` / `PerceptionResult` remain primary contracts.
- Domain `Provenance` authoritative; `ProvenanceRecord` derived (not touched).
- Additive conversion diagnostics (not touched).
- Typed relationships in `PerceptionGraph` (`build_perception_graph` still used;
  typed `EvidenceRelation` construction remains deferred).
- ERROR evidence excluded from fusion; WARNING evidence eligible — now enforced
  in the orchestrated path via `EvidenceValidator().validate_collection()`
  before `EvidenceFusion().fuse()` (`test_phase_b_error_evidence_excluded_from_fusion`).
- Partial results preserve valid evidence (`test_partial_results_preserve_valid_evidence`).
- No unsupported certainty (fusion contract unchanged).

---

## 5. External API and dependency compatibility

- No new dependencies added.
- No changes to `pyproject.toml`, `config.yaml`, schemas, or REST/VIRL modules.
- No new background threads, processes, or model instances.
- `ToolRegistry._call_lock` still serializes tool execution (single VLM worker).

---

## 6. Residual compatibility risks

| Risk | Severity | Notes |
|---|---|---|
| `_legacy_run_unified_pipeline` retained on `ToolRegistry` | Low | Intentionally kept for `orchestrator=None` callers; production never executes it. Removal requires separate authorization. |
| `reason_perception` added to `DefaultVisualReasoningOrchestrator` | Low | Additive method; `reason()` unchanged. |
| `VisualReasoningOrchestrator` Protocol added in application layer | Low | Additive type only; no runtime behavior change. |

No breaking API changes were observed in the full test suite (672 passed).

---

*Document: C1_1_BACKWARD_COMPATIBILITY_REPORT.md*
