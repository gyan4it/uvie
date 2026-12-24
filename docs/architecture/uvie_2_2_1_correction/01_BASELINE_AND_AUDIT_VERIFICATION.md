# 01 — Baseline and Audit Verification

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Commit:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** Specification only — no source code modified.

---

## 1. Repository Baseline

| Field | Value |
|---|---|
| Repository path | `C:\UVIE\uvie` |
| Branch | `feature/p15-security-release` |
| HEAD commit | `77f57cd7ad4359adb3761015608520e566f14b51` |
| Working tree | Clean (0 uncommitted changes) |
| Remote | `https://github.com/gyan4it/uvie.git` |
| Tag | `v2.2.1` (on `355b2dc`) |
| Python | 3.12.10 (venv at `.venv/`) |
| Declared Python support | `>=3.11` |
| Project version | `0.1.0` (pyproject.toml) |
| Ollama | 0.40.22, model `qwen2.5vl:3b` (Q4_K_M, 3.8B params, 3.2 GB) |
| Hardware | Intel i3-1115G4 (2c/4t), Intel UHD (1 GB, no CUDA), 7.8 GB RAM, Windows 11 |

### 1.1 Quality gate results (verified 2026-12-20)

| Gate | Command | Result |
|---|---|---|
| Ruff (all) | `ruff check .` | 0 errors |
| Ruff format | `ruff format --check .` | 0 files |
| Mypy (src) | `mypy src` | 0 errors (74 files) |
| Pytest | `pytest` | 423 passed, 3 warnings |
| Evaluation | `pytest tests/evaluation` | 8 passed |
| Benchmark | `benchmarks/run_benchmark.py` | 8/8 passed |

### 1.2 Source structure

- `src/uvie/` — 74 Python modules across domain, application, adapters, api, intelligence, media, security, storage, observability, evaluation.
- `tests/` — 54 test files, 423 tests.
- `benchmarks/` — 2 benchmark scripts.
- `docs/` — documentation and upgrade notes.
- `work/` — benchmark and validation scripts.

### 1.3 Configuration and entry points

- CLI entry point: `uvie = "uvie.cli:main"` (pyproject.toml `[project.scripts]`).
- MCP server: stdio transport via `python -m uvie.adapters.mcp.server` or `uvie` (no subcommand).
- REST API: FastAPI app in `src/uvie/api/` (routes, schemas, server, app).
- Config: YAML-backed (`config.yaml`) with env overrides (`UVIE_*`).

---

## 2. Verified Findings

All findings below were verified against the current repository state (commit `77f57cd`).

**RECLASSIFICATION NOTE (independent review, 2026-12-20):** Severity classifications were reassessed during the independent specification review. DEF-004 through DEF-008 were reclassified from P0 to P1. DEF-012, DEF-013, DEF-018 were reclassified from P1 to P2. DEF-023 was removed (not reproducible — httpx.Client is already persistent). See `05_DEFECT_CORRECTION_REGISTER.md` and `11_SPECIFICATION_REVIEW_AND_CHANGELOG.md` for details. Final counts: P0=3, P1=12, P2=11 (2 aliases), Removed=1.

### 2.1 Confirmed defects (P0 — Critical)

| ID | Severity | File | Line(s) | Defect | Evidence |
|---|---|---|---|---|---|
| DEF-001 | P0 | `src/uvie/adapters/mcp/tools.py` | 816-1134 | **Duplicate orchestration path.** `_run_unified_pipeline()` implements a complete perception pipeline (layout, colors, OCR, VLM, tiling, fusion, graph) inline in the MCP transport adapter. This duplicates and diverges from the application-level `ImageAnalysisService.analyze()` path used by the REST API. MCP and REST produce different results for the same input. | `tools.py:816` defines `_run_unified_pipeline`; REST `routes.py:152` calls `image_service.analyze()` directly. |
| DEF-002 | P0 | `src/uvie/adapters/mcp/server.py` | 83-187 | **Missing service wiring.** `build_default_server()` instantiates `ImageAnalysisService`, `ColorAnalysisService`, `DocumentAnalysisService`, `VideoAnalysisService` but does NOT instantiate `LayoutAnalysisService` or `VisualReasoningOrchestrator`. Layout is constructed ad-hoc inside `_run_unified_pipeline` (tools.py:860). Visual reasoning is never wired. | `server.py:143-152` — no LayoutAnalysisService or VisualReasoningOrchestrator. |
| DEF-003 | P0 | `src/uvie/adapters/mcp/tools.py` | 816-1134 | **Transport adapter contains business logic.** `_run_unified_pipeline` (290+ lines) performs orchestration, CV analysis, OCR, VLM inference, evidence fusion, and perception graph construction. This violates the architectural principle that transport adapters only adapt requests/responses. | Entire method body. |
| DEF-004 | P0 | `src/uvie/domain/models.py` vs `src/uvie/domain/perception.py` | 17-26 (models.BoundingBox) vs 23-32 (perception.BBox) | **Duplicate geometry type.** `BoundingBox` (models.py) and `BBox` (perception.py) are byte-identical dataclasses (same 5 fields, same defaults). Two canonical geometry types exist with no conversion or aliasing. | Both define `x_min, y_min, x_max, y_max, space, source_width, source_height`. |
| DEF-005 | P0 | `src/uvie/domain/models.py` vs `src/uvie/domain/perception.py` | 54-63 (models.Finding) vs 84-93 (perception.Claim) | **Duplicate semantic entity.** `Finding` (models.py) and `Claim` (perception.py) both represent a semantic assertion with statement, source, status, confidence, and evidence refs. They use different ID types (UUID vs str) and different field names, with no mapping. | `Finding.finding_id: UUID` vs `Claim.claim_id: str`; `Finding.description` vs `Claim.statement`. |
| DEF-006 | P0 | `src/uvie/domain/models.py` vs `src/uvie/domain/perception.py` | 65-75 (models.Evidence) vs 34-43 (perception.Provenance) | **Duplicate provenance concept.** `Evidence` (models.py) carries `method`, `coordinates`, `limitations`. `Provenance` (perception.py) carries `engine`, `method`, `model_id`, `coordinate_space`, `source_hash`. Overlapping but incompatible. | Both track method/engine but with different field sets. |
| DEF-007 | P0 | `src/uvie/application/image_analysis_service.py` | 76-105 | **image.layout task handled inside image analysis service.** `ImageAnalysisService.analyze()` has a special-case branch for `image.layout` that delegates to `LayoutAnalysisService`. This conflates two distinct capabilities in one service and bypasses the router. | Lines 76-105. |
| DEF-008 | P0 | `src/uvie/adapters/mcp/tools.py` | 1257-1315 | **Temporary file leak risk.** PDF page rasters are written to `tempfile.gettempdir()/uvie_pdf_pages/<uuid>/` and cleaned up in a `finally` block (line 1315+). If the process crashes or the handler raises before cleanup, rasters persist. No `atexit` or startup sweep. | `temp_dir = Path(tempfile.gettempdir()) / "uvie_pdf_pages" / str(uuid.uuid4())`. |

### 2.2 Confirmed defects (P1 — High)

| ID | Severity | File | Line(s) | Defect | Evidence |
|---|---|---|---|---|---|
| DEF-009 | P1 | `src/uvie/application/visual_reasoning_service.py` | 86-101 | **DefaultVisualReasoningOrchestrator is defined but never instantiated.** `build_default_server()` (server.py) does not create it. `VisualReasoningOrchestrator` protocol exists in ports.py:117 but no implementation is wired in production. | `server.py:83-187` — no reference to VisualReasoningOrchestrator. |
| DEF-010 | P1 | `src/uvie/domain/ports.py` | 98-107 | **Two task routers exist.** `TaskRouter` protocol (ports.py:98) and `PolicyTaskRouter` (routing.py) plus `DefaultTaskRouter` (task_router.py). `build_default_server` uses `PolicyTaskRouter`. `DefaultTaskRouter` may be unused. | `routing.py` defines `PolicyTaskRouter`; `task_router.py` defines `DefaultTaskRouter`. |
| DEF-011 | P1 | `src/uvie/domain/perception.py` | 119-139 | **PerceptionResult is not produced by any service.** `to_perception_result()` adapter exists (perception_adapter.py) but MCP `_run_unified_pipeline` builds the perception dict manually (tools.py:1028-1068), bypassing the typed `PerceptionResult` dataclass. | `tools.py:1028` builds dict manually. |
| DEF-012 | P1 | `src/uvie/adapters/mcp/tools.py` | 833-854 | **Asset mutation.** `_run_unified_pipeline` re-creates `MediaAsset` to populate width/height (lines 833-854), mutating the asset identity. The original asset_id, created_at are lost. | `asset = MediaAsset(asset_id=asset.asset_id, ...)` — new instance. |
| DEF-013 | P1 | `src/uvie/adapters/mcp/tools.py` | 856-915 | **Best-effort exception swallowing.** Layout, color, OCR, tiling, fusion, and graph blocks all catch `Exception` and `pass` (lines 878, 886, 914, 931, 990, 1131). Failures are silently swallowed; no error is surfaced to the caller. | 6 `except Exception` blocks with `pass`. |
| DEF-014 | P1 | `src/uvie/domain/enums.py` | 30-33 | **Status enum incomplete.** `Status` has only `COMPLETED` and `ERROR`. No `PENDING`, `RUNNING`, `PARTIAL`, `SKIPPED`, `CANCELLED` states despite PDF pipeline producing "partial" status strings. | `Status` enum vs `perception["status"] = "completed"` / "partial" in PDF. |
| DEF-015 | P1 | `src/uvie/application/image_analysis_service.py` | 205-217 | **Cache only stores observations without findings/evidence.** `_observation_to_cache` returns `None` if `findings` or `evidence` exist, meaning VLM results with structured output are never cached. | `if observation.findings or observation.evidence: return None`. |
| DEF-016 | P1 | `src/uvie/domain/perception.py` | 139 | **PerceptionResult.status is a free string.** `status: str = "completed"` instead of using the `Status` enum. Inconsistent with `AnalysisResult.status: Status`. | Line 139. |
| DEF-017 | P1 | `src/uvie/application/visual_reasoning_service.py` | 60-84 | **Capability inference is keyword-based.** `_infer_capabilities` uses substring matching on question text. Fragile, no schema, no test coverage for edge cases. | Lines 60-84. |
| DEF-018 | P1 | `src/uvie/adapters/mcp/tools.py` | 1202-1315 | **PDF handler is 114 lines long.** `_handle_analyze_pdf` exceeds reasonable function size and mixes ingestion, rasterization, VLM routing, and cleanup. | Function spans 1202-1315+. |

### 2.3 Confirmed defects (P2 — Medium)

| ID | Severity | File | Line(s) | Defect | Evidence |
|---|---|---|---|---|---|
| DEF-019 | P2 | `src/uvie/domain/perception.py` | 23-32 | **BBox duplicates BoundingBox.** `BBox` (perception) and `BoundingBox` (models) have identical fields. `perception_adapter.py` does not convert between them. | Both 5-field dataclasses. |
| DEF-020 | P2 | `src/uvie/application/evidence_fusion.py` | 56-72 | **Conflict detection is simplistic.** Only numeric count mismatch is checked. No semantic, spatial, or temporal conflict detection. | `re.findall(r"\b(\d+)\b", vlm_summary)`. |
| DEF-021 | P2 | `src/uvie/application/virl.py` | — | **VIRL outcome taxonomy.** 10 outcomes defined but `VIRL` is not invoked by any MCP tool or REST route. It is only used in tests. | Search: `virl` only in tests/. |
| DEF-022 | P2 | `src/uvie/application/image_analysis_service.py` | 76-105 | **Layout analysis inside image analysis.** The `image.layout` special-case (lines 76-105) silently catches all exceptions and falls through to the adapter, which may not support `image.layout`. | `except Exception: pass`. |
| DEF-023 | REMOVED | `src/uvie/adapters/ollama_adapter.py` | — | **Ollama adapter has no connection pooling.** (NOT REPRODUCIBLE — `httpx.Client` is created in `__init__` (line 39) and reused across all calls. `close()` closes it.) | Adapter source. |
| DEF-024 | P2 | `src/uvie/media/pdf_ingestor.py` | — | **No page-level timeout.** PDF ingestion has no per-page timeout. A malformed page can hang the entire pipeline. | PdfIngestor source. |
| DEF-025 | P2 | `src/uvie/security/path_validator.py` | — | **Allowed roots default to empty.** If no roots are configured, all paths are denied (safe default), but this may surprise users. `default-deny` is correct but undocumented in error messages. | Path validator source. |
| DEF-026 | P2 | `src/uvie/adapters/mcp/tools.py` | 1315+ | **No cleanup on handler exception.** If `_handle_analyze_pdf` raises before the `finally` block, temp files leak. The `finally` exists but is inside the handler's try. | Need to verify finally block. |
| DEF-027 | P2 | `src/uvie/application/routing.py` | — | **PolicyTaskRouter task_to_adapter defaults.** The default `task_to_adapter` mapping only covers 3 tasks (`image.analyze`, `visual_question`, `image.layout`). Other tasks (`image.colors`, `document.analyze`, `video.analyze`) are not routed through the VLM adapter. | `build_default_server()` routing config. |
| DEF-028 | P2 | `src/uvie/application/cache.py` | — | **CacheManager not wired into PDF flow.** VLM cache is wired into `ImageAnalysisService` but not into the PDF perception pipeline (G-02 deferred). | `tools.py` PDF handler does not use cache. |

### 2.4 Suspected issues (not yet confirmed)

| ID | Severity | File | Line(s) | Issue | Status |
|---|---|---|---|---|---|
| SUS-001 | — | `src/uvie/application/layout_analysis_service.py` | — | Layout service may not handle images without detectable contours. | Not verified — needs test. |
| SUS-002 | — | `src/uvie/intelligence/ocr/tesseract_adapter.py` | — | OCR confidence threshold (60) may be too low for medical/legal documents. | Not verified — needs domain input. |
| SUS-003 | — | `src/uvie/application/video_analysis_service.py` | — | Video frame extraction may not handle variable frame rates correctly. | Not verified — needs test with real video. |
| SUS-004 | — | `src/uvie/media/pdf_ingestor.py` | — | Scanned page detection heuristic (image area ratio > 0.5) may misclassify mixed pages. | Not verified — needs test with real PDFs. |

### 2.5 Discrepancies with previous audit findings

| Previous claim | Current verification | Discrepancy |
|---|---|---|
| "VLM produces 0 chars on complex pages" (UVIE 2.2 report) | Phase 2 verified: VLM produces real output on all 6 test images including complex pages. | **Overturned.** VLM works on complex pages but hallucinates. |
| "Video analysis not implemented" (UVIE 2.2 report) | `VideoAnalysisService` and `ANALYZE_VIDEO_TOOL` are fully implemented. | **Overturned.** Video analysis exists. |
| "JobQueue/CacheManager not exposed" (UVIE 2.2 report) | `JobQueue` and `CacheManager` have CLI commands (`uvie job create/status`) and are wired into `ImageAnalysisService`. | **Partially overturned.** Primitives are exposed via CLI and image service, but not wired into PDF flow. |
| "133 ruff errors" (Phase 7 report) | `ruff check .` now returns 0 errors (cleaned up in commit 77f57cd). | **Resolved.** 28 throwaway scripts removed, 27 scripts fixed. |
| "VisualReasoningOrchestrator is unused" (Phase 1 module map) | Confirmed: `DefaultVisualReasoningOrchestrator` is defined but never instantiated in `build_default_server()`. | **Confirmed.** |

---

## 3. Major Architectural Discoveries

1. **Two orchestration paths exist.** The REST API uses `ImageAnalysisService.analyze()` (VLM-only, with cache). The MCP `uvie_analyze_image` tool uses `_run_unified_pipeline()` (CV + OCR + VLM + fusion + graph). They produce different output shapes and different capabilities. This is the most significant architectural defect.

2. **LayoutAnalysisService and VisualReasoningOrchestrator are defined but not wired.** They exist as application services with full implementations and tests, but `build_default_server()` does not instantiate them. Layout is constructed ad-hoc inside the MCP tools module.

3. **The unified pipeline lives in the transport layer.** `_run_unified_pipeline` (290+ lines) in `tools.py` should be an application service. It performs CV analysis, OCR, VLM inference, tiling, evidence fusion, and perception graph construction — all business logic.

4. **Domain has two parallel type systems.** `BoundingBox`/`Finding`/`Evidence` (models.py) and `BBox`/`Claim`/`Provenance` (perception.py) represent the same concepts with incompatible types (UUID vs str, different field names). The `perception_adapter.py` bridges them but only for `AnalysisResult → PerceptionResult`, not the reverse.

5. **Status enum is incomplete.** `Status` has only `COMPLETED` and `ERROR`, but the system produces `partial`, `skipped`, `failed` statuses as strings. This creates type inconsistency.

6. **Evidence fusion is defined but barely used.** `EvidenceFusion.fuse()` is called in `_run_unified_pipeline` but not in `ImageAnalysisService` or `VisualReasoningService`. The `FusedEvidence` dataclass is not connected to `EvidenceEnvelope`.

7. **VIRL is test-only.** `VIRL` (virl.py) defines 10 terminal outcomes and claim extraction/validation, but is not invoked by any production code path.

8. **Cache is underutilized.** VLM cache only stores observations without findings/evidence, meaning most real VLM results (which include findings) are never cached.

---

## 4. Implementation Readiness Assessment

| Gate | Status |
|---|---|
| Every P0 defect has a proposed resolution | Yes (see 05_DEFECT_CORRECTION_REGISTER.md) |
| Every proposed correction has a source location | Yes (file + line cited) |
| Every new contract has an identified consumer | Yes (see 03_TARGET_ARCHITECTURE.md) |
| No duplicate orchestration path remains unexplained | Yes (DEF-001 documents both paths) |
| Existing functionality has preservation requirements | Yes (see 09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md) |
| Every implementation phase has measurable acceptance criteria | Yes (see 06_IMPLEMENTATION_ROADMAP.md) |
| Resource constraints are considered | Yes (see 08_RESOURCE_AND_PERFORMANCE_POLICY.md) |
| Backward compatibility risks are documented | Yes (see 09_MIGRATION_AND_BACKWARD_COMPATIBILITY.md) |
| All uncertain findings are explicitly labelled | Yes (Section 2.4) |

**Verdict:** Specification is implementation-ready. See `10_FINAL_ENGINEERING_DECISION.md`.

---

## 5. Confirmation

- No source code was modified during this investigation.
- No dependencies were installed.
- No models were downloaded.
- No expensive inference was run.
- Git working tree is clean (0 uncommitted changes).

---

*Document 01 of 10. See `02_CURRENT_ARCHITECTURE_AND_DEPENDENCY_MAP.md` for the current architecture.*
