# Phase 15.1 Integration Audit

## Integration status table

| Component | Implemented | Unit Tested | CLI Integrated | MCP Integrated | Real File Tested | Status |
|---|---|---|---|---|---|---|
| ProjectRootRegistry | Yes | Yes | Yes (project register/list) | No | Yes | Partially integrated |
| StagingManager | Yes | Yes | No | No | Yes (tests) | Standalone only |
| Configuration system | Yes | Yes | Yes (config show) | Yes (build_default_server) | Yes | Fully integrated |
| Error taxonomy | Yes | Yes (contract) | Indirect | Yes (MCP error mapping) | N/A | Fully integrated |
| Geometry engine (OpenCV) | Yes | Yes | No | Yes (uvie_analyze_layout) | Yes (synthetic + real) | Fully integrated (MCP) |
| OCR (Tesseract) | Yes | Yes | No | Yes (uvie_read_document) | Yes (tests, fake) | Partially integrated (real Tesseract not exercised via MCP yet) |
| PDF ingestion (PyMuPDF) | Yes | Yes | Yes (analyze) | No | Yes (real SET-3.pdf) | Partially integrated |
| Tiling engine | Yes | Yes | No | No | Synthetic | Standalone only |
| PolicyTaskRouter | Yes | Yes | No | No (server uses DefaultTaskRouter) | No | Standalone only |
| ModelOutput validation | Yes | Yes | No | No | No | Standalone only |
| EvidenceFusion | Yes | Yes | No | No | No | Standalone only |
| PerceptionResult (v2.0) | Yes | Yes | No | No (legacy output) | No | Standalone only |
| PerceptionGraph | Yes | Yes | No | No | No | Standalone only |
| Image quality analyzer | Yes | Yes | Yes (analyze) | No | Synthetic | Partially integrated |
| JobManifest/JobStore/JobQueue | Yes | Yes | No | No | Yes (tests) | Standalone only |
| CacheManager | Yes | Yes | No | No | Yes (tests) | Standalone only |
| ImageComparator | Yes | Yes | Yes (compare) | No (placeholder) | Yes (synthetic) | Partially integrated |
| DocumentRecreationAudit | Yes | Yes | No | No | Yes (synthetic + real DOCX) | Partially integrated |
| CLI | Yes | Yes (6 tests) | N/A | N/A | Yes | Fully integrated |
| MCP interfaces | Yes (7 tools) | Yes | N/A | Yes | Partial | Partially integrated (upgraded primitives not wired) |
| REST interfaces | Yes (FastAPI) | Yes (unit) | N/A | N/A | Not tested this phase | Partially integrated |
| SDK | Yes | Yes (unit) | N/A | N/A | Not tested this phase | Partially integrated |

## Integration gaps (confirmed)

1. **Upgraded primitives not wired into MCP/REST** — geometry works via `uvie_analyze_layout`, but PolicyTaskRouter, EvidenceFusion, PerceptionResult v2, PerceptionGraph, JobQueue, CacheManager, Tiling, and DocumentRecreationAudit are not exposed through MCP/REST.
2. **Project roots stored separately** from config (`~/.uvie/project_roots.json` vs YAML/env).
3. **SSIM simplified** — uniform-window implementation, not scikit-image.
4. **Quality analysis does not trigger preprocessing** — advisory only.
5. **Resource monitoring incomplete** — peak RAM not tracked in job manifests.
6. **VLM benchmark cases skipped** — model available at runtime but not in test env.
7. **DOCX metadata stale** (cosmetic, unrelated to UVIE).

## Minimal-fix policy

Only low-risk, directly related fixes will be applied in this phase. Architectural wiring of all primitives into MCP/REST is a future phase.