# 05 — Defect Correction Register

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## Severity Definitions

| Severity | Definition | Examples |
|---|---|---|
| **P0** | Critical — blocks production readiness, data integrity risk, or security vulnerability | Duplicate orchestration paths, silent data loss, path traversal |
| **P1** | High — significant functionality gap, incorrect behavior, or major maintenance burden | Unused core service, incomplete status enum, cache never hits |
| **P2** | Medium — quality issue, performance concern, or incomplete feature | Simplistic conflict detection, no connection pooling, no batching |

---

## P0 Defects (Critical)

### DEF-001: Duplicate orchestration path

| Field | Value |
|---|---|
| **ID** | DEF-001 |
| **Severity** | P0 |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 816-1134 (`_run_unified_pipeline`) |
| **Root cause** | MCP `uvie_analyze_image` and `uvie_perceive` call `_run_unified_pipeline()`, which implements layout, colors, OCR, tiling, VLM, fusion, and graph construction inline. REST `analyze_image` calls `ImageAnalysisService.analyze()` (VLM only). Two different execution paths produce different output shapes and capabilities for the same input. |
| **Observable consequence** | MCP users get full perception (regions, text blocks, fusion, graph). REST users get VLM-only output. Inconsistent API surface. |
| **Proposed correction** | Extract `_run_unified_pipeline` body into `VisualReasoningOrchestrator.reason()`. MCP and REST both call the orchestrator. Transport adapters only serialize results. |
| **Dependencies** | Phase B (application services), Phase C (canonical orchestration) |
| **Regression tests** | `test_mcp_tools.py`, `test_api_routes.py` — verify both transports produce identical output shape for same input. |
| **Acceptance criteria** | MCP `uvie_analyze_image` and REST `POST /v1/analyze/image` return identical top-level keys and perception structure. |

### DEF-002: Missing service wiring in build_default_server

| Field | Value |
|---|---|
| **ID** | DEF-002 |
| **Severity** | P0 |
| **File** | `src/uvie/adapters/mcp/server.py` |
| **Line(s)** | 83-187 (`build_default_server`) |
| **Root cause** | `LayoutAnalysisService` and `VisualReasoningOrchestrator` are not instantiated. Layout is constructed ad-hoc in `tools.py:863`. Visual reasoning is never wired. |
| **Observable consequence** | `VisualReasoningOrchestrator` is defined but unused. Layout service is created per-call instead of being shared. |
| **Proposed correction** | Add `LayoutAnalysisService(OpenCVLayoutAnalyzer())` and `DefaultVisualReasoningOrchestrator(...)` to `build_default_server()`. Pass them to `ToolRegistry` and `create_router`. |
| **Dependencies** | DEF-001 (orchestrator extraction) |
| **Regression tests** | `test_mcp_tools.py` — verify layout and visual reasoning tools work. |
| **Acceptance criteria** | `build_default_server()` instantiates all 6 application services. |

### DEF-003: Transport adapter contains business logic

| Field | Value |
|---|---|
| **ID** | DEF-003 |
| **Severity** | P0 |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 816-1134, 1202-1315, 461-496, 499-527 |
| **Root cause** | `_run_unified_pipeline`, `_handle_analyze_pdf`, `_raster_complexity_signals`, `_vlm_complexity_score` contain CV analysis, OCR, VLM inference, evidence fusion, perception graph construction, image complexity scoring, and VLM routing. These are business logic, not transport adaptation. |
| **Observable consequence** | Cannot unit-test perception pipeline without MCP transport. Cannot reuse pipeline from REST/CLI. |
| **Proposed correction** | Move all business logic to `VisualReasoningOrchestrator` and individual services. Transport adapter calls orchestrator and serializes result. |
| **Dependencies** | DEF-001, DEF-002 |
| **Regression tests** | New `test_visual_reasoning_orchestrator.py` — verify pipeline produces same output as current MCP. |
| **Acceptance criteria** | `tools.py` contains only tool definitions, dispatch, path resolution, and serialization. No CV/OCR/VLM/fusion/graph logic. |

### DEF-004: Duplicate geometry type (RECLASSIFIED: P0 → P1)

| Field | Value |
|---|---|
| **ID** | DEF-004 |
| **Severity** | P1 (reclassified from P0: alias is safe, no functional impact) |
| **File** | `src/uvie/domain/models.py` (17-26) vs `src/uvie/domain/perception.py` (23-32) |
| **Root cause** | `BoundingBox` and `BBox` are byte-identical dataclasses. No alias or conversion. |
| **Observable consequence** | Two canonical geometry types. `perception_adapter.py` does not convert between them. Code may use either, causing inconsistency. |
| **Proposed correction** | Add `BBox = BoundingBox` alias in perception.py. Import `BoundingBox` from models.py. |
| **Dependencies** | None |
| **Regression tests** | `test_perception_adapter.py` — verify BBox/BoundingBox interchangeability. |
| **Acceptance criteria** | `BBox is BoundingBox` is True. All existing tests pass. |

### DEF-005: Duplicate semantic assertion type (RECLASSIFIED: P0 → P1)

| Field | Value |
|---|---|
| **ID** | DEF-005 |
| **Severity** | P1 (reclassified from P0: no data loss, conversion needed) |
| **File** | `src/uvie/domain/models.py` (54-63) vs `src/uvie/domain/perception.py` (84-93) |
| **Root cause** | `Finding` and `Claim` represent the same concept with different ID types (UUID vs str) and field names. |
| **Observable consequence** | No single canonical semantic assertion type. Perception layer uses `Claim`, legacy layer uses `Finding`. Conversion is lossy. |
| **Proposed correction** | Add `status`, `statement`, `confidence_basis` fields to `Finding`. Add `Claim = Finding` alias in perception.py. Update adapter to populate new fields. |
| **Dependencies** | DEF-004 (coordinate space) |
| **Regression tests** | `test_perception_adapter.py`, `test_evidence_envelope.py` |
| **Acceptance criteria** | `Claim is Finding` is True. All existing tests pass. |

### DEF-006: Duplicate provenance concept (RECLASSIFIED: P0 → P1)

| Field | Value |
|---|---|
| **ID** | DEF-006 |
| **Severity** | P1 (reclassified from P0: composition approach, no data loss) |
| **File** | `src/uvie/domain/models.py` (65-75) vs `src/uvie/domain/perception.py` (34-43) |
| **Root cause** | `Evidence` (data-focused) and `Provenance` (lineage-focused) overlap in tracking method/engine but are incompatible. |
| **Observable consequence** | Provenance information is split across two types. Fusion and envelope cannot trace full lineage. |
| **Proposed correction** | Add `engine`, `model_id`, `coordinate_space`, `source_hash`, `preprocessing` fields to `Evidence`. Add `Provenance.from_evidence()` factory. Keep `Provenance` as a view. |
| **Dependencies** | DEF-004, DEF-005 |
| **Regression tests** | `test_evidence_envelope.py` — verify provenance fields. |
| **Acceptance criteria** | `Evidence` carries full provenance. `Provenance.from_evidence()` produces identical data. |

### DEF-007: image.layout handled inside image analysis service (RECLASSIFIED: P0 → P1)

| Field | Value |
|---|---|
| **ID** | DEF-007 |
| **Severity** | P1 (reclassified from P0: works correctly, architectural impurity) |
| **File** | `src/uvie/application/image_analysis_service.py` |
| **Line(s)** | 76-105 |
| **Root cause** | `ImageAnalysisService.analyze()` has a special-case branch for `image.layout` that delegates to `LayoutAnalysisService`. This conflates two capabilities and bypasses the router. Exceptions are silently caught. |
| **Observable consequence** | Layout analysis goes through the image analysis service instead of being routed independently. Errors are hidden. |
| **Proposed correction** | Remove the `image.layout` branch from `ImageAnalysisService`. Route `image.layout` tasks to `LayoutAnalysisService` via the orchestrator. |
| **Dependencies** | DEF-001 (orchestrator) |
| **Regression tests** | `test_image_analysis_service.py` — verify `image.layout` is no longer handled here. |
| **Acceptance criteria** | `ImageAnalysisService.analyze()` only handles VLM tasks. Layout is routed separately. |

### DEF-008: Temporary file leak risk in PDF handler (RECLASSIFIED: P0 → P1)

| Field | Value |
|---|---|
| **ID** | DEF-008 |
| **Severity** | P1 (reclassified from P0: finally block exists; crash is edge case) |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 1257-1315+ |
| **Root cause** | PDF page rasters written to `tempfile.gettempdir()/uvie_pdf_pages/<uuid>/`. Cleanup is in a `finally` block but if the process crashes, rasters persist. No `atexit` or startup sweep. |
| **Observable consequence** | Disk space leak on crash. Stale rasters accumulate. |
| **Proposed correction** | Use `tempfile.TemporaryDirectory()` context manager (auto-cleanup on normal exit). Add startup sweep of `uvie_pdf_pages/` directory for crash recovery. Note: `atexit` does NOT handle SIGKILL/SIGTERM — do not rely on it for forced termination. The existing `finally` block (tools.py:1530) handles normal exceptions. |
| **Dependencies** | None |
| **Regression tests** | `test_mcp_tools.py` — verify temp cleanup on exception. |
| **Acceptance criteria** | No stale rasters after handler completes or crashes. |

---

## P1 Defects (High)

### DEF-009: DefaultVisualReasoningOrchestrator never instantiated

| Field | Value |
|---|---|
| **ID** | DEF-009 |
| **Severity** | P1 |
| **File** | `src/uvie/adapters/mcp/server.py` (83-187) |
| **Root cause** | `DefaultVisualReasoningOrchestrator` is defined in `visual_reasoning_service.py:86` but never instantiated in `build_default_server()` or `create_default_app()`. |
| **Observable consequence** | The canonical orchestrator exists but is unused. The MCP unified pipeline duplicates its logic. |
| **Proposed correction** | Instantiate in `build_default_server()` and `create_default_app()`. Wire to all transports. |
| **Dependencies** | DEF-001, DEF-002, DEF-003 |
| **Regression tests** | `test_visual_reasoning_service.py` — verify orchestrator produces correct output. |
| **Acceptance criteria** | `build_default_server()` creates and returns an orchestrator instance. |

### DEF-010: Two task routers with inconsistent interfaces

| Field | Value |
|---|---|
| **ID** | DEF-010 |
| **Severity** | P1 |
| **File** | `src/uvie/application/routing.py` + `src/uvie/application/task_router.py` |
| **Root cause** | `PolicyTaskRouter` (routing.py) and `DefaultTaskRouter` (task_router.py) both implement `TaskRouter` protocol but have different methods. `PolicyTaskRouter` adds `analyze_image`, `analyze_video`, `capabilities`, `health_check`, `close` (not in protocol). `DefaultTaskRouter` lacks these. REST uses `_FakeTaskRouter` (app.py:98) — a third stub. |
| **Observable consequence** | Three router implementations. REST uses a stub that only supports 2 tasks. Inconsistent behavior across transports. |
| **Proposed correction** | Consolidate to `PolicyTaskRouter`. Remove `DefaultTaskRouter` (or deprecate). Replace `_FakeTaskRouter` with `PolicyTaskRouter`. |
| **Dependencies** | DEF-009 |
| **Regression tests** | `test_task_router.py`, `test_routing.py` |
| **Acceptance criteria** | Single router implementation. REST uses same router as MCP. |

### DEF-011: PerceptionResult not produced by any service

| Field | Value |
|---|---|
| **ID** | DEF-011 |
| **Severity** | P1 |
| **File** | `src/uvie/adapters/mcp/tools.py` (1028-1068) |
| **Root cause** | `_run_unified_pipeline` builds the perception dict manually instead of using the typed `PerceptionResult` dataclass. `to_perception_result()` adapter exists but is not called. |
| **Observable consequence** | Perception output is an untyped dict. No schema validation. Inconsistent with `PerceptionResult` contract. |
| **Proposed correction** | Use `PerceptionResult` dataclass and `.to_dict()` for output. Update adapter to populate all fields. |
| **Dependencies** | DEF-004, DEF-005, DEF-006 (canonical types) |
| **Regression tests** | `test_perception_adapter.py` |
| **Acceptance criteria** | Perception output validates against `PerceptionResult` schema. |

### DEF-012: Asset mutation in unified pipeline (RECLASSIFIED: P1 → P2)

| Field | Value |
|---|---|
| **ID** | DEF-012 |
| **Severity** | P2 (reclassified from P1: asset_id lost but no functional impact) |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 833-854 |
| **Root cause** | `_run_unified_pipeline` re-creates `MediaAsset` to populate width/height, losing `asset_id`, `created_at`, and other fields. |
| **Observable consequence** | Asset identity changes mid-pipeline. Cache keys may mismatch. |
| **Proposed correction** | Mutate in place (if frozen, use `dataclasses.replace`) or populate dimensions before pipeline entry. |
| **Dependencies** | None |
| **Regression tests** | `test_mcp_tools.py` — verify asset_id preserved. |
| **Acceptance criteria** | Original `asset_id` is preserved through the pipeline. |

### DEF-013: Best-effort exception swallowing (RECLASSIFIED: P1 → P2)

| Field | Value |
|---|---|
| **ID** | DEF-013 |
| **Severity** | P2 (reclassified from P1: logging issue, not data integrity) |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 878, 886, 914, 931, 990, 1131 |
| **Root cause** | Six `except Exception: pass` blocks silently discard layout, color, OCR, tiling, fusion, and graph errors. |
| **Observable consequence** | Failures are invisible. Debugging is impossible. Partial results appear complete. |
| **Proposed correction** | Replace `pass` with structured error logging and issue recording in the perception result's `issues` list. |
| **Dependencies** | None |
| **Regression tests** | `test_mcp_tools.py` — verify errors are surfaced in `issues`. |
| **Acceptance criteria** | No silent `except: pass`. All exceptions are logged and recorded. |

### DEF-014: Status enum incomplete

| Field | Value |
|---|---|
| **ID** | DEF-014 |
| **Severity** | P1 |
| **File** | `src/uvie/domain/enums.py` |
| **Line(s)** | 30-33 |
| **Root cause** | `Status` has only `COMPLETED` and `ERROR`. System produces `partial`, `skipped`, `failed` as free strings. |
| **Observable consequence** | Type inconsistency. `PerceptionResult.status` is `str` instead of `Status`. |
| **Proposed correction** | Add `PENDING`, `RUNNING`, `PARTIAL`, `SKIPPED`, `FAILED`, `CANCELLED` to `Status` enum. Change `PerceptionResult.status` to `Status`. |
| **Dependencies** | DEF-011 (typed perception result) |
| **Regression tests** | `test_perception_adapter.py`, `test_mcp_tools.py` |
| **Acceptance criteria** | All status values are enum members. No free-string statuses. |

### DEF-015: Cache only stores observations without findings

| Field | Value |
|---|---|
| **ID** | DEF-015 |
| **Severity** | P1 |
| **File** | `src/uvie/application/image_analysis_service.py` |
| **Line(s)** | 205-217 |
| **Root cause** | `_observation_to_cache` returns `None` if `findings` or `evidence` exist. Most real VLM results include findings, so they are never cached. |
| **Observable consequence** | VLM cache hit rate is near zero in production. Repeated identical queries re-run inference. |
| **Proposed correction** | Extend cache to store findings and evidence (with schema version bump). Or document that cache is summary-only and add a separate full-result cache. |
| **Dependencies** | None |
| **Regression tests** | `test_image_analysis_service.py` — verify cache stores findings. |
| **Acceptance criteria** | VLM results with findings are cached and retrieved correctly. |

### DEF-016: PerceptionResult.status is free string

| Field | Value |
|---|---|
| **ID** | DEF-016 |
| **Severity** | P1 |
| **File** | `src/uvie/domain/perception.py` |
| **Line(s)** | 139 |
| **Root cause** | `status: str = "completed"` instead of `Status` enum. |
| **Observable consequence** | Inconsistent with `AnalysisResult.status: Status`. No type safety. |
| **Proposed correction** | Change to `status: Status = Status.COMPLETED`. Update `to_dict()` to serialize `.value`. |
| **Dependencies** | DEF-014 |
| **Regression tests** | `test_perception_adapter.py` |
| **Acceptance criteria** | `PerceptionResult.status` is `Status` enum. |

### DEF-017: Capability inference is keyword-based

| Field | Value |
|---|---|
| **ID** | DEF-017 |
| **Severity** | P1 |
| **File** | `src/uvie/application/visual_reasoning_service.py` |
| **Line(s)** | 60-84 |
| **Root cause** | `_infer_capabilities` uses substring matching on question text. Fragile, no schema validation. |
| **Observable consequence** | Misspelled or paraphrased questions may not trigger the right capabilities. |
| **Proposed correction** | Add explicit `capabilities` parameter to `reason()`. Keep keyword inference as fallback. Add test coverage for edge cases. |
| **Dependencies** | None |
| **Regression tests** | `test_visual_reasoning_service.py` — add edge-case tests. |
| **Acceptance criteria** | Explicit capabilities override inference. Inference handles at least 20 common phrasings per capability. |

### DEF-018: PDF handler exceeds reasonable function size (RECLASSIFIED: P1 → P2)

| Field | Value |
|---|---|
| **ID** | DEF-018 |
| **Severity** | P2 (reclassified from P1: maintainability, not correctness) |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 1202-1315+ (~470 lines) |
| **Root cause** | `_handle_analyze_pdf` mixes argument validation, path resolution, ingestion, rasterization, VLM routing, and cleanup. |
| **Observable consequence** | Hard to test, maintain, and review. |
| **Proposed correction** | Decompose into: `_validate_pdf_args()`, `_ingest_pdf()`, `_rasterize_pages()`, `_run_vlm_selection()`, `_cleanup_temp()`. Move orchestration to application service. |
| **Dependencies** | DEF-001 (orchestrator) |
| **Regression tests** | `test_mcp_tools.py` — verify PDF analysis still works after decomposition. |
| **Acceptance criteria** | No single function exceeds 100 lines. All existing PDF tests pass. |

---

## P2 Defects (Medium)

### DEF-019: BBox duplicates BoundingBox

See DEF-004 (same root cause, P2 severity for the perception-layer alias aspect).

### DEF-020: Conflict detection is simplistic

| Field | Value |
|---|---|
| **ID** | DEF-020 |
| **Severity** | P2 |
| **File** | `src/uvie/application/evidence_fusion.py` |
| **Line(s)** | 56-72 |
| **Root cause** | Conflict detection only checks numeric count mismatch between VLM summary and OCR blocks. Uses `re.findall(r"\b(\d+)\b", ...)` which matches any number. |
| **Observable consequence** | False positives on unrelated numbers. No spatial, temporal, or semantic conflict detection. |
| **Proposed correction** | Scope number extraction to count-related patterns. Add spatial conflict detection (overlapping regions with different labels). |
| **Dependencies** | None |
| **Regression tests** | `test_evidence_fusion.py` — add conflict detection tests. |
| **Acceptance criteria** | No false positives on non-count numbers. Spatial conflicts detected. |

### DEF-021: VIRL is test-only

| Field | Value |
|---|---|
| **ID** | DEF-021 |
| **Severity** | P2 |
| **File** | `src/uvie/application/virl.py` |
| **Root cause** | `VisionInferenceReliabilityLayer` is defined and tested but not invoked in any production code path. |
| **Observable consequence** | VLM inference results are not validated through VIRL. Terminal outcomes (timeout, transport error, etc.) are not classified in production. |
| **Proposed correction** | Wire VIRL into `ImageAnalysisService.analyze()` or the orchestrator. Classify adapter responses. |
| **Dependencies** | DEF-001 (orchestrator) |
| **Regression tests** | `test_virl.py` + new integration test. |
| **Acceptance criteria** | VLM responses produce VIRL terminal outcomes in production. |

### DEF-022: Layout analysis inside image analysis service

See DEF-007 (same root cause).

### DEF-023: No connection pooling in OllamaAdapter (REMOVED — NOT REPRODUCIBLE)

**Review finding:** `OllamaAdapter.__init__` (ollama_adapter.py:39) creates `self._client = httpx.Client(base_url=..., timeout=...)` and stores it as an instance attribute. `analyze_image` (line 121), `health_check` (line 85), and `_model_digest` (line 70) all reuse `self._client`. `close()` (line 145) closes it. Connection pooling is already implemented. DEF-023 is **not reproducible** and has been removed from the defect register.

---### DEF-024: No page-level timeout in PDF ingestion

| Field | Value |
|---|---|
| **ID** | DEF-024 |
| **Severity** | P2 |
| **File** | `src/uvie/media/pdf_ingestor.py` |
| **Root cause** | `PdfIngestor.ingest()` has no per-page timeout. A malformed page can hang. |
| **Observable consequence** | Entire pipeline hangs on bad page. |
| **Proposed correction** | Add per-page timeout (configurable, default 30s). Skip timed-out pages with error. |
| **Dependencies** | None |
| **Regression tests** | `test_pdf_ingestor.py` — verify timeout handling. |
| **Acceptance criteria** | Timed-out pages are skipped and reported. |

### DEF-025: Allowed roots default to empty

| Field | Value |
|---|---|
| **ID** | DEF-025 |
| **Severity** | P2 |
| **File** | `src/uvie/security/path_validator.py` |
| **Root cause** | Default `allowed_input_roots` is empty list. All paths denied. Safe but surprising. |
| **Observable consequence** | Users with no config cannot analyze any files. Error message does not explain why. |
| **Proposed correction** | Improve error message to explain allowed roots. Add `uvie doctor` guidance. |
| **Dependencies** | None |
| **Regression tests** | `test_path_validator.py` |
| **Acceptance criteria** | Error message includes instructions for configuring allowed roots. |

### DEF-026: No cleanup on handler exception

| Field | Value |
|---|---|
| **ID** | DEF-026 |
| **Severity** | P2 |
| **File** | `src/uvie/adapters/mcp/tools.py` |
| **Line(s)** | 1257-1315 |
| **Root cause** | `finally` block exists but cleanup may not run if process crashes (SIGKILL). No `atexit` handler. |
| **Observable consequence** | Stale rasters on crash. |
| **Proposed correction** | Add `atexit.register(cleanup_func)` for the temp directory. Add startup sweep. |
| **Dependencies** | DEF-008 |
| **Regression tests** | `test_mcp_tools.py` |
| **Acceptance criteria** | No stale rasters after crash (verified by manual test). |

### DEF-027: PolicyTaskRouter task_to_adapter defaults incomplete

| Field | Value |
|---|---|
| **ID** | DEF-027 |
| **Severity** | P2 |
| **File** | `src/uvie/application/routing.py` + `src/uvie/adapters/mcp/server.py` |
| **Line(s)** | server.py:120-125 |
| **Root cause** | `task_to_adapter` mapping only covers 3 tasks. Other tasks (`image.colors`, `document.analyze`, `video.analyze`) are not routed. |
| **Observable consequence** | These tasks cannot be routed through the VLM adapter even if a model supports them. |
| **Proposed correction** | Expand `task_to_adapter` to include all supported tasks. Or document that deterministic tasks don't need VLM routing. |
| **Dependencies** | None |
| **Regression tests** | `test_routing.py` |
| **Acceptance criteria** | All 7 Task enum values have a routing entry or explicit "not applicable" marker. |

### DEF-028: CacheManager not wired into PDF flow

| Field | Value |
|---|---|
| **ID** | DEF-028 |
| **Severity** | P2 |
| **File** | `src/uvie/adapters/mcp/tools.py` (PDF handler) |
| **Root cause** | VLM cache is wired into `ImageAnalysisService` but not into the PDF perception pipeline. Repeated PDF analysis re-runs VLM on the same pages. |
| **Observable consequence** | Wasted VLM inference on repeated PDF analysis. |
| **Proposed correction** | Pass `CacheManager` to PDF handler. Cache VLM results per page (keyed by page image hash). |
| **Dependencies** | DEF-015 (cache stores findings) |
| **Regression tests** | `test_mcp_tools.py` — verify cache hit on repeated PDF analysis. |
| **Acceptance criteria** | Repeated PDF analysis with same pages uses cached VLM results. |

---

## Summary

| Severity | Count | IDs |
|---|---|---|
| P0 | 3 | DEF-001 (duplicate orchestration), DEF-002 (missing service wiring), DEF-003 (business logic in transport) |
| P1 | 12 | DEF-004 (geometry duplicate), DEF-005 (assertion duplicate), DEF-006 (provenance duplicate), DEF-007 (layout in image service), DEF-008 (temp file leak), DEF-009 (orchestrator unused), DEF-010 (two routers), DEF-011 (PerceptionResult not produced), DEF-014 (Status enum), DEF-015 (cache findings), DEF-016 (status free string), DEF-017 (keyword capability inference) |
| P2 | 11 | DEF-012 (asset mutation), DEF-013 (exception swallowing), DEF-018 (PDF handler size), DEF-019 (BBox duplicate, alias of DEF-004), DEF-020 (conflict detection), DEF-022 (layout in image service, alias of DEF-007), DEF-024 (page timeout), DEF-025 (empty allowed roots), DEF-026 (no crash cleanup), DEF-027 (incomplete router mapping), DEF-028 (cache not in PDF flow) |
| Removed | 1 | DEF-023 (not reproducible — httpx.Client already persistent in __init__) |
| **Total active** | **25 unique entries** (2 aliases: DEF-019, DEF-022) | |

---

*Document 05 of 10. See `06_IMPLEMENTATION_ROADMAP.md` for the implementation plan.*
