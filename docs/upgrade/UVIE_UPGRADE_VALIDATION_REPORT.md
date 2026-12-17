# UVIE Upgrade Validation Report (Before vs After)

## 1. Validation run

End-to-end validation executed via `benchmarks/validate_upgrades.py` (synthetic, non-sensitive fixtures) on 2026-12-01. All upgraded primitives exercised successfully.

## 2. Before vs after comparison

| Capability | Before upgrade | After upgrade (Phases 0–15) |
|---|---|---|
| Input path handling | Restrictive allowed roots; manual staging; `PATH_NOT_ALLOWED` | `ProjectRootRegistry` + `StagingManager` with provenance and cleanup; secure validation retained |
| Configuration | Basic YAML + env overrides | Centralized typed config (staging, workers, vision/ocr/pdf, retries) |
| Error taxonomy | 14 codes | 27 codes with remediation/stage/job/page context + `make_error` |
| Geometry/layout | OpenCV contours, alignment, spacing | + content bbox, margins, blank ratio, connected components, line counts, columns, overlap, skew, table-grid candidate, graphic regions |
| OCR | Tesseract spans with box/confidence | + coordinate_space, engine_version, preprocessing, grouped lines, provenance, confidence_basis, status |
| PDF ingestion | None (manual rasterization) | `PdfIngestor`: metadata, page count, dimensions, rotation, native text + coords, image/drawing counts, page classification, page ranges |
| Adaptive processing | Fixed resize only | `TilingEngine`: overlapping tiles, full coverage, max-tiles cap, coordinate mapping |
| VLM coupling | Hard-coded Ollama in server | `PolicyTaskRouter` + `RoutingPolicy` + `ModelOutput` validation |
| Evidence handling | Summary/findings only | `EvidenceFusion`: measured/OCR/model-inferred/cross-validated/conflicts with provenance |
| Perception contract | Legacy `AnalysisResult` only | Versioned `PerceptionResult` (schema v2.0) + legacy adapter + `EvidenceStatus` |
| Relationships | None | Lightweight `PerceptionGraph` with geometric edges and evidence refs |
| Image quality | None | Heuristic quality metrics + advisory recommendations |
| Job processing | None | `JobManifest`, `JobStore`, `JobQueue` (create/run/resume/cancel), `CacheManager` |
| Comparison | Placeholder message | `ImageComparator` (pixel difference, SSIM, dimension handling) |
| Document audit | None | `DocumentRecreationAudit` structured discrepancy report |
| CLI usability | MCP server only | `doctor`, `config show`, `project register/list`, `analyze`, `compare` with JSON output |
| Benchmarks | Existing P14 harness | Synthetic benchmark runner + 8 cases + smoke test |

## 3. Validation results (representative)

| Capability | Result |
|---|---|
| Image quality | completed; dimensions 200×200; recommendations generated |
| Layout geometry | 2 regions; content bbox [20,20,181,181]; margins measured; table_grid=true |
| Tiling | 4 tiles covering full 200×200 image |
| PDF ingestion | 1 page, digital, 1 text span with pdf_points coords |
| Image comparison | dimensions match, pixel_difference 0.0, SSIM 1.0 |
| Job queue | completed, 3/3 pages |
| Cache | hit confirmed |
| Evidence fusion | 1 measured, 1 OCR, 1 model-inferred, 0 conflicts |
| Perception contract | schema v2.0, graph nodes/edges generated |
| Output validator | valid output accepted |
| Routing | policy routes to ollama, supports=true |
| Document audit | overall review; 0 missing text lines; school-name pass |
| OCR | healthy (tesseract available) |

## 4. Quality gates (final)

- `ruff check src tests`: 0 errors
- `mypy src`: 0 errors
- `pytest`: 203 passed, 3 warnings (third-party only)
- Benchmark smoke: 1 passed

## 5. Remaining limitations

- Staging/primitives not yet wired into MCP/REST services.
- Project roots stored separately from config (`~/.uvie/project_roots.json`).
- SSIM is a simple uniform-window implementation.
- No automatic preprocessing triggered by quality analysis.
- No distributed queue or resource-usage tracking beyond manifest fields.
- VLM cases skipped in benchmarks (no model configured in test environment).
- `docProps` metadata in generated DOCX files is stale (cosmetic).

## 6. Conclusion

The upgraded UVIE system now provides deterministic geometry, coordinate-aware OCR, native PDF ingestion, adaptive tiling, policy-based routing, evidence fusion, perception graph, image quality analysis, job/cache resumability, image comparison, document recreation audit, CLI usability, and a reproducible benchmark suite — all with structured, provenance-aware outputs. All quality gates are green and the upgrade is backward-compatible with existing MCP tools.