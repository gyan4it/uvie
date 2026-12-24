# 02 — Current Architecture and Dependency Map

**Document:** UVIE 2.2.1 Engineering Correction Specification  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Commit:** `77f57cd7ad4359adb3761015608520e566f14b51`

---

## 1. Current Architecture Overview

UVIE 2.2.1 is a local-first visual intelligence system with three transport surfaces (MCP stdio, REST FastAPI, CLI) sharing a partially common application layer. The architecture is layered but has significant duplication and divergence.

### 1.1 Layer diagram

```
┌─────────────────────────────────────────────────────────────┐
│  Transport Layer                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │  MCP Server   │  │  REST API    │  │  CLI         │      │
│  │  (stdio)      │  │  (FastAPI)   │  │  (argparse)  │      │
│  │  11 tools     │  │  5 routes    │  │  12 cmds     │      │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘      │
│         │                 │                 │               │
├─────────┴─────────────────┴─────────────────┴───────────────┤
│  Application Layer                                          │
│  ┌─────────────────┐ ┌─────────────────┐ ┌──────────────┐  │
│  │ ImageAnalysis   │ │ ColorAnalysis   │ │ Document     │  │
│  │ Service         │ │ Service         │ │ Analysis     │  │
│  └────────┬────────┘ └────────┬────────┘ └──────┬───────┘  │
│  ┌────────┴────────┐ ┌────────┴────────┐ ┌──────┴───────┐  │
│  │ LayoutAnalysis  │ │ VideoAnalysis   │ │ VisualReason │  │
│  │ Service         │ │ Service         │ │ Orchestrator │  │
│  └─────────────────┘ └─────────────────┘ └──────────────┘  │
│  ┌─────────────────┐ ┌─────────────────┐ ┌──────────────┐  │
│  │ EvidenceFusion  │ │ VIRL            │ │ TaskRouter   │  │
│  └─────────────────┘ └─────────────────┘ └──────────────┘  │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ _run_unified_pipeline (tools.py — DUPLICATE)        │    │
│  └─────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────┤
│  Domain Layer                                               │
│  models.py (BoundingBox, MediaAsset, Finding, Evidence,      │
│    AnalysisResult, ModelObservation, ModelMetadata)          │
│  perception.py (BBox, Provenance, Region, TextBlock,        │
│    Measurement, Claim, Issue, PerceptionResult)              │
│  perception_graph.py (GraphNode, GraphEdge, PerceptionGraph) │
│  evidence_envelope.py (EvidenceEnvelope, 10 classes)         │
│  enums.py (MediaType, Task, SourceType, Status,              │
│    CoordinateSpace, EvidenceStatus)                          │
│  ports.py (10 protocols)                                    │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure / Adapters                                  │
│  OllamaAdapter (VLM)  │  TesseractOCRAdapter (OCR)          │
│  OpenCVLayoutAnalyzer │  PillowColorAnalyzer                │
│  OpenCVVideoProcessor │  PdfIngestor (PyMuPDF)              │
│  PathValidator        │  CacheManager  │  JobQueue           │
│  StagingStore         │  TempStore     │  ResourceGate      │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Actual Runtime Execution Paths

### 2.1 MCP path (primary, 11 tools)

`uvie` (no args) → `cli.main()` → `mcp_main()` → `stdio_server()` → `UvieMCPServer.run()`

- `build_default_server()` (server.py:83) creates: OllamaAdapter, PolicyTaskRouter, DefaultResultNormalizer, CacheManager (optional), ColorAnalysisService, DocumentAnalysisService, VideoAnalysisService.
- **Not created:** LayoutAnalysisService, VisualReasoningOrchestrator.
- `ToolRegistry` (tools.py:574) dispatches 11 tools under a global lock (`_call_lock`).
- `uvie_analyze_image` → `_run_unified_pipeline()` (tools.py:816) — the full perception pipeline (layout, colors, OCR, tiling, VLM, fusion, graph).
- `uvie_analyze_layout` → `ImageAnalysisService.analyze()` with `image.layout` task (which delegates to LayoutAnalysisService internally).
- `uvie_perceive` → `_run_unified_pipeline()` (no VLM by default? Actually vlm_policy="always" default).
- `uvie_analyze_pdf` → `_handle_analyze_pdf()` (1202+) — ingestion, rasterization, selective VLM, cleanup.

### 2.2 REST path (5 routes)

`uvie serve` → `serve()` (server.py) → `create_default_app()` (app.py:83)

- `create_default_app` uses `_FakeTaskRouter` (app.py:98-119) — a stub that only supports `image.analyze` and `visual_question`.
- `OllamaAdapter` instantiated without `max_input_dimension` (defaults 1024) and with placeholder model ID.
- `create_router` (routes.py:125) wires 5 endpoints: health, analyze/image, analyze/colors, analyze/document, analyze/layout, analyze/video.
- REST `analyze_image` → `image_service.analyze()` (VLM only, with cache) — **different from MCP's unified pipeline**.
- REST does NOT have: visual_question, compare, perceive, audit, tile, analyze_pdf endpoints.

### 2.3 CLI path (12 commands)

`uvie <command>` → `cli.main()` → dispatches to cmd_* functions.

- `doctor`, `diagnose`, `config show`, `project register/list`, `analyze`, `compare`, `audit`, `perceive`, `tile`, `job create/status`.
- `perceive` calls `build_default_server()._registry.call_tool("uvie_perceive", ...)` — reuses MCP path.
- `analyze` does PDF ingestion or image quality only — does not use unified pipeline.

### 2.4 Key divergence

| Capability | MCP | REST | CLI |
|---|---|---|---|
| Image analysis (VLM) | Unified pipeline (CV+OCR+VLM+fusion+graph) | VLM only (image_service.analyze) | Quality only |
| Layout analysis | Unified pipeline + dedicated tool | Dedicated endpoint | No |
| Colors | Dedicated tool + unified | Dedicated endpoint | No |
| OCR/Document | Dedicated tool + unified | Dedicated endpoint | No |
| Video | Dedicated tool | Dedicated endpoint | No |
| Visual question | Dedicated tool (VLM direct) | No | No |
| Compare images | Dedicated tool | No | Dedicated command |
| Perceive (v2.0) | Dedicated tool | No | Dedicated command |
| Audit document | Dedicated tool | No | Dedicated command |
| Tile image | Dedicated tool | No | Dedicated command |
| Analyze PDF | Dedicated tool | No | No |

**Conclusion:** MCP is the only complete surface. REST and CLI are partial and use different execution paths.

---

## 3. Dependency Map

### 3.1 Service instantiation

| Service | Instantiated in | Wired to | Used by |
|---|---|---|---|
| `ImageAnalysisService` | `build_default_server()` (server.py:138) | OllamaAdapter, PolicyTaskRouter, DefaultResultNormalizer, CacheManager | MCP tools, REST routes |
| `ColorAnalysisService` | `build_default_server()` (server.py:143) | PillowColorAnalyzer | MCP tools, REST routes |
| `DocumentAnalysisService` | `build_default_server()` (server.py:147) | TesseractOCRAdapter (adaptive) | MCP tools, REST routes |
| `VideoAnalysisService` | `build_default_server()` (server.py:152) | OpenCVVideoProcessor | MCP tools, REST routes |
| `LayoutAnalysisService` | **NOT instantiated** in server.py. Created ad-hoc in tools.py:860 and image_analysis_service.py:83 | OpenCVLayoutAnalyzer (created inline) | MCP unified pipeline, REST analyze_layout (inline) |
| `VisualReasoningOrchestrator` | **NOT instantiated** anywhere | — | Defined but unused |
| `EvidenceFusion` | **NOT instantiated** as service. Created inline in tools.py:978 | — | MCP unified pipeline only |
| `VIRL` | **NOT instantiated** in production | — | Tests only |

### 3.2 Orchestrator usage

| Orchestrator | Location | Used in production? | Used in tests? |
|---|---|---|---|
| `PolicyTaskRouter` | `routing.py` | Yes (MCP build_default_server) | Yes |
| `DefaultTaskRouter` | `task_router.py` | No | Yes |
| `_FakeTaskRouter` | `app.py:98` | Yes (REST create_default_app) | Yes |
| `DefaultVisualReasoningOrchestrator` | `visual_reasoning_service.py:86` | **No** | Yes |
| `DefaultResultNormalizer` | `result_normalizer.py` | Yes (both MCP and REST) | Yes |

### 3.3 Adapter instances

| Adapter | Instantiated in | Shared across transports? |
|---|---|---|
| `OllamaAdapter` | `build_default_server()` (server.py:111) and `create_default_app()` (app.py:120) | No — separate instances |
| `TesseractOCRAdapter` | `build_default_server()` (server.py:147) | MCP only; REST creates its own |
| `OpenCVLayoutAnalyzer` | Created inline in tools.py:863 and image_analysis_service.py:83 | No — new instance per call |
| `PillowColorAnalyzer` | `build_default_server()` (server.py:143) | MCP only |
| `OpenCVVideoProcessor` | `build_default_server()` (server.py:152) | MCP only |

---

## 4. Duplicate and Unused Components

### 4.1 Duplicate domain types

| Concept | Type A (models.py) | Type B (perception.py) | Status |
|---|---|---|---|
| Geometry | `BoundingBox` (UUID-agnostic, CoordinateSpace) | `BBox` (identical fields) | **Exact duplicate** — no conversion |
| Semantic assertion | `Finding` (UUID id, category, label, description, source_type, confidence, evidence_refs: list[UUID]) | `Claim` (str id, statement, source, status, confidence, evidence_refs: list[str]) | **Semantic duplicate** — different ID types and field names |
| Provenance | `Evidence` (evidence_id, kind, asset_ref, coordinates, timestamp_ms, text_excerpt, method, limitations) | `Provenance` (engine, method, model_id, coordinate_space, source_hash, timestamp, preprocessing) | **Overlapping** — different focus (data vs lineage) |
| Perception result | `AnalysisResult` (request_id, status: Status, task, summary, findings, evidence, measurements, limitations, model, timing_ms) | `PerceptionResult` (job_id, schema_version, input, page, regions, text_blocks, objects, measurements, relationships, claims, issues, engines, status: str, provenance) | **Different schemas** — AnalysisResult is legacy, PerceptionResult is v2.0 |

### 4.2 Duplicate orchestration

| Implementation | Location | Lines | Status |
|---|---|---|---|
| `_run_unified_pipeline` | `tools.py:816-1134` | ~320 | **Active in MCP** (duplicate of application logic) |
| `ImageAnalysisService.analyze` | `image_analysis_service.py:72-131` | ~60 | **Active in REST** (VLM only) |
| `DefaultVisualReasoningOrchestrator.reason` | `visual_reasoning_service.py:103-268` | ~165 | **Defined but never instantiated** |

### 4.3 Unused abstractions

| Abstraction | Location | Status |
|---|---|---|
| `VisualReasoningOrchestrator` protocol | `ports.py:117-126` | Defined, never implemented in production |
| `DefaultVisualReasoningOrchestrator` | `visual_reasoning_service.py:86` | Defined, never instantiated |
| `VIRL` class | `virl.py` | Test-only, not invoked in production |
| `EvidenceEnvelope` | `evidence_envelope.py` | Defined (Phase 3), not yet consumed by services |
| `FusedEvidence` | `evidence_fusion.py:14` | Returned by fusion, not connected to EvidenceEnvelope |
| `DefaultTaskRouter` | `task_router.py` | Only used in tests |
| `PerceptionResult` (typed) | `perception.py:126` | Built manually as dict in tools.py, not used as typed object |

### 4.4 Transport adapter doing business logic

| File | Method | Business logic present |
|---|---|---|
| `tools.py` | `_run_unified_pipeline` | Layout, colors, OCR, tiling, VLM, fusion, graph |
| `tools.py` | `_handle_analyze_pdf` | Ingestion, rasterization, VLM routing, cleanup |
| `tools.py` | `_raster_complexity_signals` | Image complexity scoring |
| `tools.py` | `_vlm_complexity_score` | VLM necessity scoring |
| `tools.py` | `_handle_analyze_video` | Per-frame VLM Q&A loop |

---

## 5. Architectural Bottlenecks

1. **Global lock in ToolRegistry** (`tools.py:593`): `_call_lock` serializes all tool calls. On CPU-only hardware with 7.8 GB RAM, VLM calls (67-106s cold) block all other tools. Acceptable for single-user but not for concurrent access.

2. **No connection pooling in OllamaAdapter**: Each `analyze_image` creates a new `httpx.Client` (adapter.py). On constrained hardware, this adds TCP/TLS overhead.

3. **Layout analysis creates new analyzer per call**: `OpenCVLayoutAnalyzer()` is instantiated inline in tools.py:863 and image_analysis_service.py:83. No reuse.

4. **OCR has no batching**: Each PDF page calls OCR independently. For large documents, this is O(n) with no parallelism.

5. **Exception swallowing hides failures**: 6 `except Exception: pass` blocks in `_run_unified_pipeline` silently discard layout, color, OCR, tiling, fusion, and graph errors.

6. **No cancellation propagation**: `total_timeout_s` in PDF handler is cooperative (checked between pages) but not propagated to VLM or OCR calls.

---

## 6. Configuration and Resource Management

### 6.1 Config schema (domain/config.py)

- `SecurityConfig`: allowed_input_roots (default empty), allow_remote_urls (default False), max_image_bytes (20MB), max_video_bytes (200MB), max_pixels (40M), staging_enabled, staging_root, max_file_size_mb (500).
- `ProcessingConfig`: max_concurrent_vlm_requests (1), max_video_duration_seconds (300), max_video_frames (48), video_sampling_fps (1), temp_retention_minutes (30), max_cv_workers (2), max_ocr_workers (1), max_vlm_workers (1), queue_enabled, resumable, cache_enabled, cache_dir.
- `OllamaConfig`: base_url, model_id (default "CONFIGURE_AFTER_BENCHMARK"), timeout_seconds (180), retries (1).
- `VisionConfig`: default_max_dimension (1024), global_analysis_dimension (512), tile_size (768), tile_overlap (96), max_tiles_per_page (8).

### 6.2 Resource gate (Phase 5)

- `resource_gate.py` provides `get_available_ram_mb()`, `check_ram_available()`, `ram_precheck()`.
- Wired into PDF handler (tools.py) but not into image analysis or VLM inference.

### 6.3 Cache

- `CacheManager` (cache.py) provides fingerprint-based caching.
- Wired into `ImageAnalysisService` (VLM observations only, and only if no findings/evidence).
- OCR cache added in Phase 5 (content-hash keyed, versioned).
- Not wired into PDF perception flow.

---

*Document 02 of 10. See `03_TARGET_ARCHITECTURE.md` for the proposed canonical architecture.*
