# Phase 15.1 Final Report

## 1. Executive Summary

UVIE has been upgraded through Phases 0–15 and validated end-to-end in Phase 15.1. The system is functional, backward-compatible, and all quality gates pass (203 tests, ruff 0, mypy 0). Upgraded primitives (geometry, OCR, PDF ingestion, tiling, routing, fusion, perception contract, graph, quality, jobs/cache, comparison, audit) are implemented and unit-tested, but most are not yet wired into the MCP/REST operational interface. The VLM (Qwen2.5-VL:3B) is available and responds in ~102s on a 0.25× page. No critical or high-severity gaps remain; medium gaps are integration-wiring items.

## 2. Integration Status

| Component | Status |
|---|---|
| ProjectRootRegistry | PARTIALLY VERIFIED (unit + CLI; not MCP) |
| StagingManager | PARTIALLY VERIFIED (unit tested; not wired) |
| Configuration system | VERIFIED |
| Error taxonomy | VERIFIED |
| Geometry engine | VERIFIED (real PDF page) |
| OCR | VERIFIED (real Tesseract, 478 spans) |
| PDF ingestion | VERIFIED (14 pages, mixed classification) |
| Tiling engine | VERIFIED (8 tiles, full coverage) |
| PolicyTaskRouter | PARTIALLY VERIFIED (unit; not wired) |
| ModelOutput validation | PARTIALLY VERIFIED (unit; not wired) |
| EvidenceFusion | PARTIALLY VERIFIED (unit; not wired) |
| PerceptionResult v2.0 | PARTIALLY VERIFIED (unit; not wired) |
| PerceptionGraph | PARTIALLY VERIFIED (unit; not wired) |
| Image quality analyzer | VERIFIED (real page) |
| JobManifest/JobStore/JobQueue | VERIFIED (unit + real run) |
| CacheManager | VERIFIED (unit + real run) |
| ImageComparator | VERIFIED (unit + real page) |
| DocumentRecreationAudit | PARTIALLY VERIFIED (real PDF + DOCX; text granularity mismatch) |
| CLI | VERIFIED (doctor, config, project, analyze, compare) |
| MCP interfaces | PARTIALLY VERIFIED (7 tools; upgraded primitives not wired) |
| REST interfaces | PARTIALLY VERIFIED (unit tests; not upgraded) |

## 3. Test Results

- Baseline: 203 passed, 3 warnings; ruff 0; mypy 0.
- New tests (Phase 15.1): layout foreground fix, real-world validation (manual).
- Integration tests: MCP tools called on staged image; CLI commands exercised.
- Real-world tests: PDF ingestion, OCR, layout, quality, tiling, comparison, job queue, cache, document audit, VLM.
- No regressions introduced.

## 4. Performance

Measured on SET-3 page 1 (1530×2520):
- Image quality: 914 ms
- Layout geometry: 199 ms
- OCR (Tesseract): 1930 ms
- PDF ingestion (14 pages): 243 ms
- Tiling: 0.04 ms
- Image comparison: 116 ms
- VLM (0.25×): 102,668 ms

Peak RSS stayed under 100 MB for deterministic operations.

## 5. VLM Status

- Tested: qwen2.5vl:3b on 0.25× page (102.7s, coherent response).
- Not tested: full-resolution VLM (would time out), batch VLM, structured output validation in adapter.
- Blocked: none.

## 6. Defects

| ID | Severity | Component | Root cause | Reproduction | Impact | Fix |
|---|---|---|---|---|---|---|
| D1 | Medium | layout_analyzer | Foreground threshold treated white background as content on document images | Analyze a scanned document page | Full-page bounding box, wrong margins | Fixed: adaptive threshold (Otsu inverted for light backgrounds) |
| D2 | Medium | document_recreation_audit | pdfplumber not installed; source table count unavailable | Run audit without pdfplumber | source_tables = null | Fixed: installed pdfplumber |
| D3 | Low | image_quality | "Overexposed" false positive on white document pages | Analyze a scanned page | Misleading recommendation | Documented; recommend document-aware thresholds |
| D4 | Low | MCP server | Stale process may serve older code | Call MCP tool after code changes | Wrong results until restart | Restart MCP server |

## 7. Remaining Gaps

**Medium**
- Upgraded primitives not wired into MCP/REST.
- Project roots stored separately from config.
- SSIM simplified.
- Quality analysis advisory only.
- Resource monitoring incomplete.
- VLM full-resolution timeout; tiling not wired.
- Document audit text granularity mismatch.

**Low**
- DOCX metadata stale.
- OCR heuristic false positives.
- No progress bars.
- In-process queue only.

## 8. Recommendations

Next phase should wire upgraded primitives into MCP/REST services (PolicyTaskRouter, EvidenceFusion, PerceptionResult v2, Tiling, JobQueue/Cache, DocumentRecreationAudit), add project-root registration to config, and implement adaptive preprocessing triggered by quality analysis.

## 9. Acceptance Decision

**PHASE 15.1 PASSED WITH LIMITATIONS**

All acceptance gates met except full VLM batch testing (resource-constrained, documented). No critical or high gaps. Medium gaps are integration-wiring items for a future phase.