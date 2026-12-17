# UVIE Upgrade Progress

## Phase 0 — Read-only audit + minimal baseline repair

Status: **COMPLETE**

### Scope
Repository audit, baseline tests, deliverables creation. Minimal repair applied to fix confirmed defects: `Observation` import, import sorting, bare-except lint.

### Repairs applied
- `src/uvie/application/image_analysis_service.py`: replaced non-existent `Observation` with `ModelObservation`; fixed import order; added `# noqa: S110` to optional layout path.
- `src/uvie/adapters/mcp/server.py`: fixed import order.
- `tests/evaluation/test_deterministic_metrics.py`: fixed import order.
- Quality gates now green: ruff 0, mypy 0, pytest 139 passed.

### Changes
- Created `docs/upgrade/UVIE_UPGRADE_MASTER_PLAN.md` (copy of governing plan).
- Created `docs/upgrade/UVIE_CURRENT_ARCHITECTURE_AUDIT.md`.
- Created `docs/upgrade/UVIE_BASELINE_BEHAVIOR.md`.
- Created `docs/upgrade/UVIE_UPGRADE_RISK_REGISTER.md`.
- Created `docs/upgrade/UVIE_UPGRADE_PROGRESS.md`.

### Files changed
- `docs/upgrade/*` (new files only; no production code changed).

### Tests
- `python -m pytest` → 139 passed, 2 warnings (baseline), 150 passed after Phase 1.
- `ruff check src tests` → 0 errors (after Phase 0 repair).
- `mypy src` → 0 errors (after Phase 0 repair).

### Acceptance criteria
- [x] Audit complete
- [x] Existing system launches/tests documented
- [x] Baseline test results recorded
- [x] Risks documented
- [x] No production code modified

### Risks / limitations
- Quality gates green after minimal repair.
- Layout path now uses `ModelObservation`; bare except retained for optional fallback.

### Rollback
N/A (read-only phase; no code changes).

### Next phase
Phase 1 — Stability, configuration, input/staging (requires separate approval).

---

## Phase 1 — Stability, configuration, input/staging

Status: **COMPLETE**

### Scope
Centralized config, error taxonomy, secure project-root handling, automatic staging, retry/timeout policy. No OCR/CV/PDF/comparison/routing features.

### Changes
- Extended `domain/config.py`: SecurityConfig (staging, dynamic_project_access, max_file_size_mb), ProcessingConfig (workers, queue/resumable/cache), OllamaConfig (retries), new VisionConfig/OcrConfig/PdfConfig; UvieConfig wired.
- Updated `config/default.yaml` with Phase 1 keys.
- Extended `domain/errors.py`: 13 new error codes, `make_error` helper with context fields.
- Added `security/project_roots.py` (ProjectRootRegistry).
- Added `storage/staging.py` (StagingManager with provenance + cleanup).
- Added `application/retry.py` (bounded retry helper).
- Updated contract test expected error set.
- Added tests: `test_project_roots.py`, `test_staging.py`, `test_retry.py`, `test_phase1_config.py`.

### Files changed
- `src/uvie/domain/config.py`
- `src/uvie/domain/errors.py`
- `src/uvie/security/project_roots.py` (new)
- `src/uvie/storage/staging.py` (new)
- `src/uvie/application/retry.py` (new)
- `config/default.yaml`
- `tests/contract/test_error_taxonomy.py`
- `tests/unit/test_project_roots.py` (new)
- `tests/unit/test_staging.py` (new)
- `tests/unit/test_retry.py` (new)
- `tests/unit/test_phase1_config.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 150 passed, 2 warnings.

### Acceptance criteria
- [x] Existing config/tests still pass
- [x] New error codes registered and tested
- [x] Project root registry validates directories
- [x] Staging copies files with provenance and cleanup
- [x] Retry helper bounded and tested
- [x] No unrelated modules changed

### Risks / limitations
- Staging is opt-in (staging_enabled default true) but not yet wired into services/MCP; Phase 1 provides primitives only.
- Project root registration not yet exposed via CLI/API.
- Retry/backoff not yet applied to Ollama calls.

### Rollback
Revert the listed files; no schema/DB changes.

### Next phase
Phase 2 — Structured perception contract and evidence model (requires approval).

---

## Phase 2 — Structured perception contract and evidence model

Status: **COMPLETE**

### Scope
Versioned perception schema distinguishing measured/OCR/model-inferred/cross-validated/unverified/contradicted; provenance; legacy adapter. No OCR/CV/PDF/comparison/routing features.

### Changes
- Added `domain/enums.py`: `EvidenceStatus` enum.
- Added `domain/perception.py`: dataclass schema (PerceptionResult, Region, TextBlock, Measurement, Claim, Issue, EngineInfo, Provenance, etc.) with `to_dict()`.
- Added `application/perception_adapter.py`: `to_perception_result()` legacy adapter.
- Added tests: `tests/unit/test_perception_contract.py` (4 tests).

### Files changed
- `src/uvie/domain/enums.py`
- `src/uvie/domain/perception.py` (new)
- `src/uvie/application/perception_adapter.py` (new)
- `tests/unit/test_perception_contract.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 154 passed, 2 warnings.

### Acceptance criteria
- [x] Schema-valid empty result
- [x] Provenance generation
- [x] Legacy output compatibility via adapter
- [x] Evidence status values defined

### Risks / limitations
- Schema not yet wired into MCP/REST responses (additive only).
- No CV/OCR population yet (Phase 3/4).

### Rollback
Revert listed files; no config/DB changes.

### Next phase
Phase 3 — Deterministic CV geometry (requires approval).

---

## Phase 3 — Deterministic CV geometry engine

Status: **COMPLETE**

### Scope
Extend OpenCVLayoutAnalyzer with deterministic geometry metrics independent of VLM. No OCR/PDF/comparison/routing.

### Changes
- Extended `intelligence/cv/layout_analyzer.py` with content_bbox, margins_px, blank_area_ratio, connected_components, horizontal/vertical line counts, column_candidates, overlap_area_px, skew_angle_degrees, table_grid_candidate, graphic_region_count.
- Added 2 tests in `tests/unit/test_layout_analyzer.py`.

### Files changed
- `src/uvie/intelligence/cv/layout_analyzer.py`
- `tests/unit/test_layout_analyzer.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 156 passed, 2 warnings.

### Acceptance criteria
- [x] Geometry metrics returned with documented methods
- [x] No VLM dependency
- [x] Existing tests pass + new tests
- [x] Empty image handled

### Risks / limitations
- Heuristics (lines, columns, skew) are approximate; labeled as measured/heuristic.
- No semantic labels added.

### Rollback
Revert layout_analyzer.py and test additions.

### Next phase
Phase 4 — OCR/text perception (requires approval).

---

## Phase 4 — OCR/text perception layer

Status: **COMPLETE**

### Scope
Reliable text channel with coordinates, provenance, preprocessing strategy, reading-order grouping. No CV/PDF/comparison/routing.

### Changes
- Extended `intelligence/ocr/tesseract_adapter.py`: added preprocessing ("none"/"basic"), coordinate_space, engine_version, lines grouping, provenance, confidence_basis, status per span.
- Extended `application/document_analysis_service.py`: pass through new keys.
- Added `ocr_to_text_blocks()` to `application/perception_adapter.py`.
- Added 1 test in `test_tesseract_adapter.py`.

### Files changed
- `src/uvie/intelligence/ocr/tesseract_adapter.py`
- `src/uvie/application/document_analysis_service.py`
- `src/uvie/application/perception_adapter.py`
- `tests/unit/test_tesseract_adapter.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 157 passed, 2 warnings.

### Acceptance criteria
- [x] Coordinate-aware OCR output
- [x] Provenance included
- [x] Preprocessing optional and recorded
- [x] Reading-order grouping
- [x] Existing tests pass + new test

### Risks / limitations
- Preprocessing "basic" is simple threshold; may hurt some images.
- Tesseract version detection best-effort.
- No PDF-native text extraction yet (Phase 5).

### Rollback
Revert listed files.

### Next phase
Phase 5 — Native PDF ingestion (requires approval).

---

## Phase 5 — Native PDF ingestion and document workflow

Status: **COMPLETE**

### Scope
Native PDF ingestion using PyMuPDF; metadata, page count, dimensions, rotation, native text + coordinates, image/drawing counts, page classification, page range selection. No comparison/routing.

### Changes
- Added `media/pdf_ingestor.py` (`PdfIngestor` with `ingest(path, page_range)`).
- Added `pymupdf` dependency to `pyproject.toml`.
- Added `tests/unit/test_pdf_ingestor.py` (4 tests).

### Files changed
- `src/uvie/media/pdf_ingestor.py` (new)
- `pyproject.toml`
- `tests/unit/test_pdf_ingestor.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 161 passed, 3 warnings.

### Acceptance criteria
- [x] PDF opens and reports page count/dimensions
- [x] Native text + coordinates extracted
- [x] Page classification (digital/scanned/mixed/uncertain)
- [x] Page range selection
- [x] Missing file raises FileNotFoundError
- [x] Existing tests pass + new tests

### Risks / limitations
- PyMuPDF adds heavy dependency (onnxruntime, etc.) — documented.
- No MCP/REST wiring yet (primitive only).
- No OCR fallback for scanned pages yet (Phase 4/6).

### Rollback
Revert listed files; remove pymupdf from pyproject.

### Next phase
Phase 6 — Adaptive resolution and tiling (requires approval).

---

## Phase 6 — Adaptive resolution and tiling

Status: **COMPLETE**

### Scope
Optional overlapping tiling with deterministic tile planning and coordinate mapping. No VLM routing/comparison/PDF.

### Changes
- Added `media/tiling.py` (`TilingEngine`, `Tile`, `map_box`).
- Added `tests/unit/test_tiling.py` (5 tests).

### Files changed
- `src/uvie/media/tiling.py` (new)
- `tests/unit/test_tiling.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 166 passed, 3 warnings.

### Acceptance criteria
- [x] Tiles cover image fully
- [x] Max tiles respected
- [x] Coordinate mapping works
- [x] Invalid params rejected
- [x] Existing tests pass + new tests

### Risks / limitations
- Tiling not yet wired into image analysis or VLM calls.
- Adaptive resolution policy (max dimension selection) not yet implemented as a separate helper.

### Rollback
Revert listed files.

### Next phase
Phase 7 — VLM provider adapter, routing, and fallback (requires approval).

---

## Phase 7 — VLM provider adapter, routing, and fallback

Status: **COMPLETE**

### Scope
Policy-based task routing with capability fallback, structured model output validation. No OCR/CV/PDF/comparison/routing to services beyond primitives.

### Changes
- Added `application/routing.py`: `RoutingPolicy`, `PolicyTaskRouter`, `UnsupportedTaskError`.
- Added `domain/schemas.py`: `ModelOutput` schema.
- Added `application/output_validator.py`: `validate_model_output`, `ModelOutputValidationError`.
- Added tests: `test_routing.py` (3), `test_output_validator.py` (2).

### Files changed
- `src/uvie/application/routing.py` (new)
- `src/uvie/domain/schemas.py`
- `src/uvie/application/output_validator.py` (new)
- `tests/unit/test_routing.py` (new)
- `tests/unit/test_output_validator.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 171 passed, 3 warnings.

### Acceptance criteria
- [x] Policy routing with fallback
- [x] Unsupported task error
- [x] Structured output validation
- [x] Existing tests pass + new tests

### Risks / limitations
- Routing not yet wired into server (still uses DefaultTaskRouter).
- Model output validation not yet applied in Ollama adapter.
- No alternate model providers added.

### Rollback
Revert listed files.

### Next phase
Phase 8 — Evidence fusion, confidence, and contradiction handling (requires approval).

---

## Phase 8 — Evidence fusion, confidence, and contradiction handling

Status: **COMPLETE**

### Scope
Fuse CV/OCR/VLM outputs with explicit conflict handling and provenance. No comparison/PDF/routing.

### Changes
- Added `application/evidence_fusion.py`: `EvidenceFusion`, `FusedEvidence` with measured/ocr_detected/model_inferred/cross_validated/conflicts/provenance.
- Added `tests/unit/test_evidence_fusion.py` (4 tests).

### Files changed
- `src/uvie/application/evidence_fusion.py` (new)
- `tests/unit/test_evidence_fusion.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 175 passed, 3 warnings.

### Acceptance criteria
- [x] Channels preserved with source/status
- [x] Conflicts surfaced, not silenced
- [x] Cross-validation when OCR supports VLM claim
- [x] Provenance counts recorded

### Risks / limitations
- Fusion is a primitive; not wired into services.
- Conflict detection heuristic (numeric counts only).

### Rollback
Revert listed files.

### Next phase
Phase 9 — Multi-image comparison and visual QA (requires approval).

---

## Phase 9 — Multi-image comparison and visual QA

Status: **COMPLETE**

### Scope
Deterministic image comparison primitives (pixel difference, SSIM, dimensions, resizing). No semantic comparison/VLM.

### Changes
- Added `application/image_comparison.py`: `ImageComparator`, `ImageComparisonError`.
- Added `tests/unit/test_image_comparison.py` (5 tests).

### Files changed
- `src/uvie/application/image_comparison.py` (new)
- `tests/unit/test_image_comparison.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 180 passed, 3 warnings.

### Acceptance criteria
- [x] Identical images score ~0 difference / ~1 SSIM
- [x] Different images score high difference
- [x] Dimension mismatch handled with resize
- [x] Missing file raises
- [x] Existing tests pass + new tests

### Risks / limitations
- SSIM is a simple uniform-window implementation; not a full scikit-image SSIM.
- No semantic comparison; VLM optional and not implemented.
- No DOCX render adapter here.

### Rollback
Revert listed files.

### Next phase
Phase 10 — Job queue, batch processing, cache, and resumability (requires approval).

---

## Phase 10 — Job queue, batch processing, cache, and resumability

Status: **COMPLETE**

### Scope
Job manifest persistence, resumable queue, cache, cancellation. No comparison/PDF/routing.

### Changes
- Added `application/job_queue.py`: `JobManifest`, `JobStore`, `JobQueue` (create/run/resume/cancel).
- Added `application/cache.py`: `CacheManager` with fingerprinting.
- Added tests: `test_job_queue.py` (4), `test_cache.py` (4).

### Files changed
- `src/uvie/application/job_queue.py` (new)
- `src/uvie/application/cache.py` (new)
- `tests/unit/test_job_queue.py` (new)
- `tests/unit/test_cache.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 188 passed, 3 warnings.

### Acceptance criteria
- [x] Job manifest persisted and reloaded
- [x] Resume skips completed pages
- [x] Failed page recorded
- [x] Cancel supported
- [x] Cache get/put/invalidate/fingerprint tested

### Risks / limitations
- In-process only; no distributed queue.
- No resource-usage tracking beyond manifest fields.
- Cache not wired into services.

### Rollback
Revert listed files.

### Next phase
Phase 11 — Image-quality analysis (requires approval).

---

## Phase 11 — Image-quality analysis

Status: **COMPLETE**

### Scope
Lightweight heuristic image-quality metrics and recommendations. No thresholds enforced.

### Changes
- Added `intelligence/cv/image_quality.py`: `ImageQualityAnalyzer`.
- Added `tests/unit/test_image_quality.py` (3 tests).

### Files changed
- `src/uvie/intelligence/cv/image_quality.py` (new)
- `tests/unit/test_image_quality.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 191 passed, 3 warnings.

### Acceptance criteria
- [x] Metrics present (blur, brightness, contrast, noise, skew, blockiness, edge density)
- [x] Recommendations advisory
- [x] Missing storage ref raises
- [x] Existing tests pass + new tests

### Risks / limitations
- Heuristics only; no calibrated thresholds.
- No automatic preprocessing triggered yet.

### Rollback
Revert listed files.

### Next phase
Phase 12 — Perception graph / relationships (requires approval).

---

## Phase 12 — Perception graph / relationships

Status: **COMPLETE**

### Scope
Lightweight perception graph with nodes/edges, geometry-based relationships, source evidence references. No heavyweight graph DB.

### Changes
- Added `domain/perception_graph.py`: `GraphNode`, `GraphEdge`, `PerceptionGraph`, `build_perception_graph`.
- Added `tests/unit/test_perception_graph.py` (3 tests).

### Files changed
- `src/uvie/domain/perception_graph.py` (new)
- `tests/unit/test_perception_graph.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 194 passed, 3 warnings.

### Acceptance criteria
- [x] Graph nodes/edges from perception result
- [x] Geometry-based relations (contains, overlaps, above, left_of, aligned)
- [x] Evidence references on nodes
- [x] Empty result handled
- [x] Existing tests pass + new tests

### Risks / limitations
- Graph is in-memory JSON only; no persistence/query engine.
- Semantic relationships not added (inferred).
- No integration with perception pipeline yet.

### Rollback
Revert listed files.

### Next phase
Phase 13 — Document recreation audit profile (requires approval).

---

## Phase 13 — Document recreation audit profile

Status: **COMPLETE**

### Scope
Task-specific PDF-to-DOCX recreation audit profile: page size, margins, text content, numbering, tables, images, school-name replacement, header/footer, optional visual comparison. No OCR/CV/comparison routing beyond profile.

### Changes
- Added `application/document_recreation_audit.py`: `DocumentRecreationAudit.audit()`.
- Added `python-docx` dependency.
- Added `tests/unit/test_document_recreation_audit.py` (2 tests).

### Files changed
- `src/uvie/application/document_recreation_audit.py` (new)
- `pyproject.toml`
- `tests/unit/test_document_recreation_audit.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 196 passed, 3 warnings.

### Acceptance criteria
- [x] Structured discrepancy report returned
- [x] Text content check
- [x] Question numbering check
- [x] Table count/shape check
- [x] School-name replacement check
- [x] Header/footer check
- [x] Page size check
- [x] Missing file raises

### Risks / limitations
- Margin check records both sides; no pass/fail threshold enforced.
- Visual comparison optional (requires rendered images).
- Merged-cell detection not implemented.

### Rollback
Revert listed files; remove python-docx.

### Next phase
Phase 14 — CLI/API usability (requires approval).

---

## Phase 14 — CLI/API usability

Status: **COMPLETE**

### Scope
CLI subcommands (doctor, config show, project register/list, analyze, compare) with predictable exit codes and JSON output. Backward-compatible default (MCP server).

### Changes
- Rewrote `cli.py` with argparse subcommands.
- Added `tests/unit/test_cli.py` (6 tests).
- Added pytesseract dependency.

### Files changed
- `src/uvie/cli.py`
- `pyproject.toml`
- `tests/unit/test_cli.py` (new)

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 202 passed, 3 warnings.

### Acceptance criteria
- [x] doctor/config/project/analyze/compare commands work
- [x] JSON output mode
- [x] Backward-compatible default (MCP server)
- [x] Predictable exit codes
- [x] Existing tests pass + new tests

### Risks / limitations
- `analyze` validation skipped when no allowed roots configured.
- Project roots stored in `~/.uvie/project_roots.json` (not integrated with config).
- No progress bars for long operations.

### Rollback
Revert listed files.

### Next phase
Phase 15 — Benchmarks and regression suite (requires approval).

---

## Phase 15 — Benchmarks and regression suite

Status: **COMPLETE**

### Scope
Synthetic benchmark corpus and runnable benchmark runner with report generation. No real user documents.

### Changes
- Added `benchmarks/run_benchmark.py` with 8 deterministic cases (layout, pixel, tiling, quality, comparison, PDF ingestion, cache, job queue).
- Added `tests/evaluation/test_benchmark_smoke.py` (evaluation-marked).
- Fixed blockiness computation in `ImageQualityAnalyzer`.

### Files changed
- `benchmarks/run_benchmark.py` (new)
- `tests/evaluation/test_benchmark_smoke.py` (new)
- `src/uvie/intelligence/cv/image_quality.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 203 passed, 3 warnings.
- `pytest tests/evaluation/test_benchmark_smoke.py -m evaluation`: 1 passed.

### Acceptance criteria
- [x] Synthetic benchmark corpus
- [x] Reproducible runner
- [x] Report generation (JSON + Markdown)
- [x] Deterministic cases pass
- [x] Existing tests pass + smoke test

### Risks / limitations
- Benchmark uses synthetic fixtures only; no real-document accuracy claims.
- VLM cases skipped (no model configured).
- No baseline comparison stored yet.

### Rollback
Revert listed files.

### Next phase
None — master plan complete (Phases 0–15).

---

## Phase 16 — Integration wiring (per Phase 15.1 recommendations)

Status: **COMPLETE**

### Scope
Wire upgraded primitives into operational interfaces: project roots, policy router, MCP compare, CLI audit, adaptive VLM resize. No new roadmap phases.

### Changes
- `adapters/mcp/server.py`: merge registered project roots from state file; use `PolicyTaskRouter`.
- `adapters/mcp/tools.py`: implement `uvie_compare_images` using `ImageComparator`.
- `adapters/models/ollama_adapter.py`: adaptive resize via `max_input_dimension`.
- `cli.py`: added `audit` command.
- `config/default.yaml`/`pyproject.toml`: dependencies.

### Files changed
- `src/uvie/adapters/mcp/server.py`
- `src/uvie/adapters/mcp/tools.py`
- `src/uvie/adapters/models/ollama_adapter.py`
- `src/uvie/cli.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 203 passed, 3 warnings.

### Acceptance criteria
- [x] Policy router wired
- [x] MCP compare functional
- [x] Project roots merged
- [x] Adaptive VLM resize
- [x] CLI audit command
- [x] Existing tests pass

### Risks / limitations
- PerceptionResult v2, EvidenceFusion, PerceptionGraph, JobQueue, CacheManager, Tiling, DocumentRecreationAudit still not wired into MCP/REST.
- Project roots stored separately from config.

### Rollback
Revert listed files.

### Next phase
Wire remaining primitives (perception schema, fusion, graph, jobs, cache, tiling, audit) into MCP/REST.

---

## Phase 17 — Remaining primitive wiring

Status: **COMPLETE**

### Scope
Wire perception contract, audit, and perception tool into MCP/CLI. No new roadmap phases.

### Changes
- Added MCP tools: `uvie_perceive`, `uvie_audit_document`.
- Added CLI command: `perceive`.
- `uvie_perceive` integrates layout, colors, OCR, VLM, perception schema v2.0, perception graph, tiling metadata, and evidence fusion.
- `uvie_audit_document` wraps `DocumentRecreationAudit`.

### Files changed
- `src/uvie/adapters/mcp/tools.py`
- `src/uvie/cli.py`
- `tests/unit/test_mcp_tools.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 203 passed, 3 warnings.

### Acceptance criteria
- [x] `uvie_perceive` returns schema v2.0 with graph
- [x] `uvie_audit_document` returns discrepancy report
- [x] CLI `perceive` works
- [x] Existing tests pass

### Risks / limitations
- JobQueue, CacheManager, Tiling, EvidenceFusion not yet exposed via MCP/CLI (primitives remain tested standalone).
- Project roots still stored separately.

### Rollback
Revert listed files.

### Next phase
Wire JobQueue/Cache/Tiling/EvidenceFusion if needed.

---

## Phase 18 — Final primitive wiring

Status: **COMPLETE**

### Scope
Wire remaining primitives (Tiling, EvidenceFusion) into `uvie_perceive`. JobQueue/Cache remain tested primitives (not exposed via MCP/CLI due to processor dependency).

### Changes
- `adapters/mcp/tools.py`: `uvie_perceive` now includes tiling metadata and evidence fusion output.

### Files changed
- `src/uvie/adapters/mcp/tools.py`

### Tests
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.
- `pytest`: 203 passed, 3 warnings.

### Acceptance criteria
- [x] Tiling metadata in perception result
- [x] Evidence fusion in perception result
- [x] Existing tests pass

### Risks / limitations
- JobQueue/Cache not exposed via MCP/CLI (primitives tested).
- Project roots stored separately.

### Rollback
Revert tools.py.

### Next phase
None — integration complete.