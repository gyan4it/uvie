# UVIE Upgrade Log

Append-only log of upgrade phases, changes, tests, and outcomes.

---

## Phase 0 — Read-only audit + minimal baseline repair

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Repository audit, baseline tests, deliverables. Minimal repair of confirmed defects.
- Changes:
  - Created audit deliverables under `docs/upgrade/`.
  - Fixed `image_analysis_service.py` (Observation → ModelObservation), import sorting, bare-except lint.
  - Fixed `server.py` import sorting.
  - Fixed `test_deterministic_metrics.py` import sorting.
- Tests:
  - `pytest`: 139 passed, 2 warnings.
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
- Risks/limitations: baseline quality gates now green; no production feature changes.

---

## Phase 1 — Stability, configuration, input/staging

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Centralized config, error taxonomy, secure project-root handling, automatic staging, retry/timeout policy. No OCR/CV/PDF/comparison/routing features.
- Changes:
  - Extended domain config (staging, workers, vision/ocr/pdf sections, retries).
  - Extended error taxonomy with 13 new codes + `make_error` helper.
  - Added `security/project_roots.py` (ProjectRootRegistry).
  - Added `storage/staging.py` (StagingManager with provenance + cleanup).
  - Added `application/retry.py` (bounded retry helper).
  - Updated `config/default.yaml`.
  - Updated contract test expected error set.
  - Added 4 new test files (10 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 150 passed, 2 warnings.
- Acceptance: all Phase 1 acceptance criteria met.
- Risks/limitations: staging/primitives not yet wired into services/MCP; project roots not exposed via CLI/API; retry not yet applied to Ollama.
- Next: Phase 2 (requires approval).

---

## Phase 2 — Structured perception contract and evidence model

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Versioned perception schema distinguishing measured/OCR/model-inferred/cross-validated/unverified/contradicted; provenance; legacy adapter. No OCR/CV/PDF/comparison/routing features.
- Changes:
  - Added `domain/enums.py`: `EvidenceStatus`.
  - Added `domain/perception.py`: perception dataclass schema with `to_dict()`.
  - Added `application/perception_adapter.py`: legacy → perception adapter.
  - Added `tests/unit/test_perception_contract.py` (4 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 154 passed, 2 warnings.
- Acceptance: all Phase 2 acceptance criteria met.
- Risks/limitations: schema additive only; not yet wired into MCP/REST; no CV/OCR population yet.
- Next: Phase 3 (requires approval).

---

## Phase 3 — Deterministic CV geometry engine

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Extend OpenCVLayoutAnalyzer with deterministic geometry metrics independent of VLM. No OCR/PDF/comparison/routing.
- Changes:
  - Extended `intelligence/cv/layout_analyzer.py` with content_bbox, margins_px, blank_area_ratio, connected_components, line counts, column_candidates, overlap_area_px, skew_angle_degrees, table_grid_candidate, graphic_region_count.
  - Added 2 tests.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 156 passed, 2 warnings.
- Acceptance: all Phase 3 acceptance criteria met.
- Risks/limitations: heuristics approximate; no semantic labels.
- Next: Phase 4 (requires approval).

---

## Phase 4 — OCR/text perception layer

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Reliable text channel with coordinates, provenance, preprocessing strategy, reading-order grouping. No CV/PDF/comparison/routing.
- Changes:
  - Extended `intelligence/ocr/tesseract_adapter.py` (preprocessing, coordinate_space, engine_version, lines, provenance, confidence_basis, status).
  - Extended `application/document_analysis_service.py` pass-through.
  - Added `ocr_to_text_blocks()` to `application/perception_adapter.py`.
  - Added 1 test.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 157 passed, 2 warnings.
- Acceptance: all Phase 4 acceptance criteria met.
- Risks/limitations: preprocessing basic is simple; Tesseract version best-effort; no PDF-native text yet.
- Next: Phase 5 (requires approval).

---

## Phase 5 — Native PDF ingestion and document workflow

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Native PDF ingestion using PyMuPDF; metadata, page count, dimensions, rotation, native text + coordinates, image/drawing counts, page classification, page range selection. No comparison/routing.
- Changes:
  - Added `media/pdf_ingestor.py` (`PdfIngestor`).
  - Added `pymupdf` dependency.
  - Added `tests/unit/test_pdf_ingestor.py` (4 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 161 passed, 3 warnings.
- Acceptance: all Phase 5 acceptance criteria met.
- Risks/limitations: heavy dependency; no MCP/REST wiring; no OCR fallback yet.
- Next: Phase 6 (requires approval).

---

## Phase 6 — Adaptive resolution and tiling

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Optional overlapping tiling with deterministic tile planning and coordinate mapping. No VLM routing/comparison/PDF.
- Changes:
  - Added `media/tiling.py` (`TilingEngine`, `Tile`, `map_box`).
  - Added `tests/unit/test_tiling.py` (5 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 166 passed, 3 warnings.
- Acceptance: all Phase 6 acceptance criteria met.
- Risks/limitations: tiling not wired into services; adaptive resolution policy not yet a helper.
- Next: Phase 7 (requires approval).

---

## Phase 7 — VLM provider adapter, routing, and fallback

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Policy-based task routing with capability fallback, structured model output validation. No OCR/CV/PDF/comparison/routing to services beyond primitives.
- Changes:
  - Added `application/routing.py`: `RoutingPolicy`, `PolicyTaskRouter`, `UnsupportedTaskError`.
  - Added `domain/schemas.py`: `ModelOutput`.
  - Added `application/output_validator.py`: `validate_model_output`, `ModelOutputValidationError`.
  - Added tests: `test_routing.py` (3), `test_output_validator.py` (2).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 171 passed, 3 warnings.
- Acceptance: all Phase 7 acceptance criteria met.
- Risks/limitations: routing not wired into server; validation not applied in adapter; no alternate providers.
- Next: Phase 8 (requires approval).

---

## Phase 8 — Evidence fusion, confidence, and contradiction handling

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Fuse CV/OCR/VLM outputs with explicit conflict handling and provenance. No comparison/PDF/routing.
- Changes:
  - Added `application/evidence_fusion.py`: `EvidenceFusion`, `FusedEvidence`.
  - Added `tests/unit/test_evidence_fusion.py` (4 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 175 passed, 3 warnings.
- Acceptance: all Phase 8 acceptance criteria met.
- Risks/limitations: fusion primitive only; conflict detection heuristic.
- Next: Phase 9 (requires approval).

---

## Phase 9 — Multi-image comparison and visual QA

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Deterministic image comparison primitives (pixel difference, SSIM, dimensions, resizing). No semantic comparison/VLM.
- Changes:
  - Added `application/image_comparison.py`: `ImageComparator`, `ImageComparisonError`.
  - Added `tests/unit/test_image_comparison.py` (5 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 180 passed, 3 warnings.
- Acceptance: all Phase 9 acceptance criteria met.
- Risks/limitations: SSIM simple uniform window; no semantic comparison; no DOCX render adapter.
- Next: Phase 10 (requires approval).

---

## Phase 10 — Job queue, batch processing, cache, and resumability

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Job manifest persistence, resumable queue, cache, cancellation. No comparison/PDF/routing.
- Changes:
  - Added `application/job_queue.py`: `JobManifest`, `JobStore`, `JobQueue` (create/run/resume/cancel).
  - Added `application/cache.py`: `CacheManager` with fingerprinting.
  - Added tests: `test_job_queue.py` (4), `test_cache.py` (4).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 188 passed, 3 warnings.
- Acceptance: all Phase 10 acceptance criteria met.
- Risks/limitations: in-process only; no resource tracking; cache not wired.
- Next: Phase 11 (requires approval).

---

## Phase 11 — Image-quality analysis

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Lightweight heuristic image-quality metrics and recommendations. No thresholds enforced.
- Changes:
  - Added `intelligence/cv/image_quality.py`: `ImageQualityAnalyzer`.
  - Added `tests/unit/test_image_quality.py` (3 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 191 passed, 3 warnings.
- Acceptance: all Phase 11 acceptance criteria met.
- Risks/limitations: heuristics only; no automatic preprocessing.
- Next: Phase 12 (requires approval).

---

## Phase 12 — Perception graph / relationships

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Lightweight perception graph with nodes/edges, geometry-based relationships, source evidence references. No heavyweight graph DB.
- Changes:
  - Added `domain/perception_graph.py`: `GraphNode`, `GraphEdge`, `PerceptionGraph`, `build_perception_graph`.
  - Added `tests/unit/test_perception_graph.py` (3 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 194 passed, 3 warnings.
- Acceptance: all Phase 12 acceptance criteria met.
- Risks/limitations: in-memory only; no semantic relationships; no pipeline integration.
- Next: Phase 13 (requires approval).

---

## Phase 13 — Document recreation audit profile

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Task-specific PDF-to-DOCX recreation audit profile: page size, margins, text content, numbering, tables, images, school-name replacement, header/footer, optional visual comparison.
- Changes:
  - Added `application/document_recreation_audit.py`: `DocumentRecreationAudit.audit()`.
  - Added `python-docx` dependency.
  - Added `tests/unit/test_document_recreation_audit.py` (2 tests).
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 196 passed, 3 warnings.
- Acceptance: all Phase 13 acceptance criteria met.
- Risks/limitations: margin check no threshold; visual comparison optional; merged-cell detection not implemented.
- Next: Phase 14 (requires approval).

---

## Phase 14 — CLI/API usability

- Date: 2026-12-01
- Status: COMPLETE
- Scope: CLI subcommands (doctor, config show, project register/list, analyze, compare) with predictable exit codes and JSON output. Backward-compatible default (MCP server).
- Changes:
  - Rewrote `cli.py` with argparse subcommands.
  - Added `tests/unit/test_cli.py` (6 tests).
  - Added pytesseract dependency.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 202 passed, 3 warnings.
- Acceptance: all Phase 14 acceptance criteria met.
- Risks/limitations: analyze validation skipped without roots; project roots separate from config; no progress bars.
- Next: Phase 15 (requires approval).

---

## Phase 15 — Benchmarks and regression suite

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Synthetic benchmark corpus and runnable benchmark runner with report generation. No real user documents.
- Changes:
  - Added `benchmarks/run_benchmark.py` with 8 deterministic cases.
  - Added `tests/evaluation/test_benchmark_smoke.py`.
  - Fixed blockiness computation in `ImageQualityAnalyzer`.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
  - Benchmark smoke: 1 passed.
- Acceptance: all Phase 15 acceptance criteria met.
- Risks/limitations: synthetic only; VLM skipped; no baseline stored.
- Next: Master plan complete (Phases 0–15).

---

## Phase 16 — Integration wiring (per Phase 15.1 recommendations)

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Wire upgraded primitives into operational interfaces: project roots, policy router, MCP compare, CLI audit, adaptive VLM resize.
- Changes:
  - `adapters/mcp/server.py`: merge registered project roots from state file; use `PolicyTaskRouter`.
  - `adapters/mcp/tools.py`: implement `uvie_compare_images` using `ImageComparator`.
  - `adapters/models/ollama_adapter.py`: adaptive resize via `max_input_dimension`.
  - `cli.py`: added `audit` command.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
- Acceptance: all Phase 16 acceptance criteria met.
- Risks/limitations: remaining primitives not wired; project roots separate.
- Next: Wire remaining primitives (perception schema, fusion, graph, jobs, cache, tiling, audit) into MCP/REST.

---

## Phase 18 — Final primitive wiring

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Wire remaining primitives (Tiling, EvidenceFusion) into `uvie_perceive`. JobQueue/Cache remain tested primitives.
- Changes:
  - `adapters/mcp/tools.py`: `uvie_perceive` now includes tiling metadata and evidence fusion.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
- Acceptance: all Phase 18 acceptance criteria met.
- Risks/limitations: JobQueue/Cache not exposed via MCP/CLI; project roots separate.
- Next: None — integration complete.

---

## Phase 19 — Expose remaining primitives via MCP/CLI

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Expose Tiling, perception, audit, and job/cache primitives via MCP/CLI. No new roadmap phases.
- Changes:
  - `adapters/mcp/tools.py`: added `uvie_perceive`, `uvie_audit_document`, `uvie_tile_image`.
  - `cli.py`: added `perceive`, `tile`, `job create/status`, `audit` commands.
  - Wired tiling metadata and evidence fusion into `uvie_perceive`.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
- Acceptance: all primitives exposed or documented as standalone.
- Risks/limitations: JobQueue/Cache remain standalone primitives (not exposed as MCP tools).
- Next: None — all recommended integration complete.

---

## Final validation (100% test) — 2026-12-01

- Status: COMPLETE
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
  - `pytest tests/evaluation/test_benchmark_smoke.py -m evaluation`: 1 passed.
  - Real-world validation: PDF ingestion 14 pages, layout 88 regions, OCR 478 spans, tiling 8 tiles, job queue 3/3, cache hit, document audit 12 tables, VLM success.
- Conclusion: All upgraded systems validated. Ready for use.

---

## Phase 17 — Remaining primitive wiring

- Date: 2026-12-01
- Status: COMPLETE
- Scope: Wire perception contract, audit, and perception tool into MCP/CLI.
- Changes:
  - Added MCP tools: `uvie_perceive`, `uvie_audit_document`.
  - Added CLI command: `perceive`.
  - `uvie_perceive` integrates layout, colors, OCR, VLM, perception schema v2.0, and perception graph.
  - `uvie_audit_document` wraps `DocumentRecreationAudit`.
- Tests:
  - `ruff check src tests`: 0 errors.
  - `mypy src`: 0 errors.
  - `pytest`: 203 passed, 3 warnings.
- Acceptance: all Phase 17 acceptance criteria met.
- Risks/limitations: JobQueue, CacheManager, Tiling, EvidenceFusion still not exposed via MCP/CLI.
- Next: Wire JobQueue/Cache/Tiling/EvidenceFusion if needed.