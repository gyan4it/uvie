# Phase 16.1 — Final Report (Overall Upgrades)

## Overall status
**COMPLETE.**

## Objective
Integrate the upgraded perception components (Phases 0–15 + 15.1) into the primary image-analysis MCP tool `uvie_analyze_image`, making it a unified, evidence-based perception pipeline while preserving backward compatibility. PDF and video integration were explicitly out of scope.

## Summary of upgrades (Phases 0–16.1)
- Phase 0: Audit + minimal baseline repair (Observation import, import sorting, bare-except lint). Gates green: ruff 0, mypy 0, pytest 139.
- Phase 1: Stability, config, input/staging primitives (ProjectRootRegistry, StagingManager, retry). 150 tests.
- Phase 2: Structured perception contract (PerceptionResult v2.0, EvidenceStatus, legacy adapter). 154 tests.
- Phase 3: Deterministic CV geometry (content bbox, margins, blank ratio, components, lines, columns, overlap, skew, table-grid, graphic regions). 156 tests.
- Phase 4: OCR/text perception (coordinate-aware, preprocessing, lines, provenance). 157 tests.
- Phase 5: Native PDF ingestion (PyMuPDF: metadata, pages, dims, rotation, native text+coords, classification, page ranges). 161 tests.
- Phase 6: Adaptive resolution/tiling (TilingEngine, full coverage, coord mapping). 166 tests.
- Phase 7: VLM routing + fallback (PolicyTaskRouter, ModelOutput validation). 171 tests.
- Phase 8: Evidence fusion (measured/OCR/model-inferred/cross-validated/conflicts + provenance). 175 tests.
- Phase 9: Multi-image comparison (pixel diff, SSIM, dimension handling). 180 tests.
- Phase 10: Job queue, cache, resumability. 188 tests.
- Phase 11: Image quality analysis (blur, brightness, contrast, noise, skew, blockiness, edge density). 191 tests.
- Phase 12: Perception graph / relationships. 194 tests.
- Phase 13: Document recreation audit profile. 196 tests.
- Phase 14: CLI/API usability (doctor, config, project, analyze, compare, audit, perceive, tile, job). 202 tests.
- Phase 15: Benchmarks + regression suite (8 deterministic cases + smoke). 203 tests.
- Phase 15.1: Integration & real-world validation (PASSED WITH LIMITATIONS).
- Phase 16–19: Integration wiring (project roots, policy router, MCP compare, CLI audit, adaptive VLM resize, perceive, audit, tiling, fusion).
- **Phase 16.1: Unified image perception pipeline integration (THIS PHASE).**

## Files changed in Phase 16.1
- `src/uvie/adapters/mcp/tools.py`
  - Extracted `_handle_perceive` body into reusable `_run_unified_pipeline(asset, question, options)` returning `(perception_dict, legacy_result)`.
  - `_handle_perceive` now delegates (no behavior change).
  - `_handle_analyze_image` now runs the unified pipeline and adapts output: legacy `AnalysisResult` fields preserved + unified data under `perception` key.

## Integration components (Phase 16.1)
- Input validation + path security (unchanged, preserved via `_resolve_asset`).
- Image quality analysis (best-effort).
- Deterministic geometry (best-effort).
- OCR (best-effort).
- Adaptive tiling (metadata only).
- Policy-based VLM routing (existing).
- Evidence fusion.
- PerceptionResult v2.0 + PerceptionGraph.
- Structured MCP output (legacy fields + `perception` block).

## Quality gates (final, all green)
- `ruff check src tests`: 0 errors.
- `ruff format --check src tests`: clean (117 files).
- `mypy src`: 0 errors (68 source files).
- `pytest`: 203 passed, 3 warnings (third-party only).
- Benchmark smoke: 1 passed.
- Benchmark runner: 8/8 passed (100%).
- Whole-project format: clean on `src/` + `tests/`.

## Backward compatibility
- `test_call_analyze_image_routes`: passes (summary == "A chart.", image_service called once, question/options preserved).
- `test_call_outside_allowed_root_rejected`: passes (PATH_NOT_ALLOWED).
- Legacy fields (request_id, api_version, task, summary, findings, evidence, measurements, limitations, model, timing_ms) unchanged.
- Unified data additive under `perception`.

## Real-world test results

### A. Image (staged 200×200 solid PNG)
- `uvie_analyze_image`: status completed; summary present; perception block (schema 2.0, regions, fusion, graph). ~2.5 s.
- `uvie_perceive`: status completed; schema 2.0; fusion + graph present.

### B. Video frame (sample video.mp4, 480×854, 32.1 s)
- Probe: 480×854, 32.1 s duration; 4 frames extracted at 1 fps with timestamps (0, 999, 1998, 2998 ms) and coordinate mapping.
- Frame → `uvie_analyze_image` (unified): status completed; VLM summary present ("child sitting on sandy surface…"); **263 regions** detected; fusion `cv_count=1, vlm_count=1, conflict_count=0`; graph built.
- Confirms Phase 16.1 unified pipeline works on real video-derived frames end-to-end.

### C. Document audit (SET-3 PDF vs generated DOCX)
- Source: `QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.pdf` vs. `outputs/…SET-3.docx`.
- Overall: **review** (expected, documented).
- ✅ page_size, tables (12/12 shapes match), images_logo (1 inline shape), school_name (14 replaced, 0 old), header_footer (empty header, page-number footer).
- ⚠️ text_content, question_numbering — known text-granularity mismatch (Phase 15.1): source 64 question lines vs DOCX 66 (extra = table-cell text). Not a code defect.

### D. Comparison / tiling
- `uvie_compare_images`: SSIM 1.0 on identical images.
- `uvie_tile_image`: tiling engine plans tiles with full coverage.

## Performance
- Deterministic ops (layout + quality + OCR + tiling): <50 ms on 200×200.
- VLM inference dominates: ~2.5 s (Ollama/qwen2.5vl:3b, CPU).
- One VLM worker; sequential heavy ops; tiling capped at 8; no unbounded queues; image buffers released.

## Known limitations (gap register)
1. Staging/ProjectRootRegistry remain primitives (not auto-invoked in `_handle_analyze_image`); path security preserved via `_resolve_asset`.
2. Image quality analyzer document-awareness gap ("overexposed" false positive on white document pages) — pre-existing, documented (Phase 15.1 D3).
3. OCR "basic" preprocessing may hurt some images; not auto-triggered by quality analysis.
4. SSIM is a simple uniform-window implementation (pre-existing).
5. No per-operation RSS tracking beyond manifest fields.
6. VLM full-resolution not tested (would time out); tiling not wired to VLM calls.
7. Project roots stored separately (`~/.uvie/project_roots.json` vs config).
8. `uvie_analyze_video` is a stub (MODEL_NOT_CONFIGURED) — video out of Phase 16.1 scope; deterministic video probe + frame extraction primitives work.
9. `allowed_roots` empty in `uvie doctor` (no-config default) due to env override naming convention (`UVIE_ALLOWED_INPUT_ROOTS` vs expected `UVIE_SECURITY__ALLOWED_INPUT_ROOTS`); MCP server path (OpenCode) loads config.yaml directly and works.

## Overall upgrade trajectory
| Metric | Before (P0) | After (P16.1) |
|---|---|---|
| Tests | 139 | 203 |
| MCP tools | 7 | 10 |
| CLI commands | MCP only | doctor, config, project, analyze, compare, audit, perceive, tile, job |
| Perception schema | legacy only | v2.0 + legacy adapter |
| Geometry metrics | contours/alignment | + bbox, margins, blank ratio, components, lines, columns, overlap, skew, table-grid, graphic regions |
| OCR | spans + box/conf | + coordinate space, engine version, preprocessing, lines, provenance, status |
| PDF ingestion | none | full (metadata, pages, dims, rotation, native text+coords, classification, ranges) |
| Tiling | fixed resize | adaptive overlapping tiles, full coverage, coord mapping |
| VLM coupling | hard-coded Ollama | PolicyTaskRouter + RoutingPolicy + ModelOutput validation |
| Evidence handling | summary/findings only | measured/OCR/model-inferred/cross-validated/conflicts + provenance |
| Relationships | none | PerceptionGraph with geometric edges + evidence refs |
| Image quality | none | heuristic metrics + advisory recommendations |
| Job processing | none | JobManifest/JobStore/JobQueue + CacheManager |
| Comparison | placeholder | ImageComparator (pixel diff, SSIM) |
| Document audit | none | DocumentRecreationAudit structured discrepancy report |
| Unified image pipeline | VLM-only | quality → geometry → OCR → tiling → routing → fusion → v2 + graph |

## Next recommendation
Await further instruction. Candidate next steps:
- Phase 16.2: PDF integration (wire PdfIngestor, document audit, native text into MCP).
- Address gap items (staging auto-invocation, document-aware quality thresholds, SSIM improvement, resource monitoring).
- Video integration (probe + frame sampling → unified image pipeline per frame).

STOPPED after Phase 16.1 per spec. No further phases begun.
