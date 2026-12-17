# Phase 16.2 — Gap Register

Every row states what was checked, the evidence, and the status. Statuses are `CLOSED`,
`OPEN`, or `DEFERRED` (explicitly out of scope for 16.2 and documented).

## Acceptance gates

| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | PDF accepted through the operational MCP workflow | CLOSED | `uvie_analyze_pdf` in `ALL_TOOLS` (11 tools); real runs on 4 PDFs via `build_default_server()` |
| 2 | Secure path validation remains operational | CLOSED | `test_path_outside_allowed_roots_denied`, runtime `C:\Windows\win.ini` → `PATH_NOT_ALLOWED` |
| 3 | Configuration discrepancy resolved or documented | CLOSED | Shared `parse_roots()` in loader, MCP fallback and doctor; 14 regression tests; `UVIE_ALLOWED_INPUT_ROOTS` and `UVIE_SECURITY__ALLOWED_INPUT_ROOTS` both verified |
| 4 | PDF metadata is extracted | CLOSED | Measured `metadata` block for `SET1_digital.pdf` (Word 365 producer) and `SET3.pdf` (Word 2016, author "Lakshmi Prabha") |
| 5 | Pages are classified independently | CLOSED | 25-page real PDF → 23 digital / 2 mixed; 3-page synthetic → 1/1/1 |
| 6 | Digital pages use native extraction | CLOSED | `processing_profile: native_text_only`, 0.0 ms/page, zero image-service calls asserted |
| 7 | Scanned pages use image perception | CLOSED | Derived scan → `scanned+image_pipeline+vlm`, 97 regions, 466 text blocks, model claim returned |
| 8 | Mixed pages use hybrid processing | CLOSED | `mixed+image_pipeline`; native blocks prepended, OCR suppressed, provenance asserted |
| 9 | Per-page results are generated | CLOSED | Every page carries 18 documented fields including `complexity_score`, `vlm`, `timing_ms` |
| 10 | Document-level aggregation works | CLOSED | Counters, `overall_status`, `failed_pages`, `skipped_pages`, `errors[]`, `vlm_usage`, `resource`, `timing_ms` |
| 11 | Page order is preserved | CLOSED | `test_multipage_classifications_and_page_order` asserts `[1, 2, 3]` |
| 12 | Partial failures are handled | CLOSED | `test_preparation_failure_recorded_per_page` → `partial`, `failed_pages == [2, 3]`; `test_document_time_budget_skips_remaining_pages` → `skipped_pages == [2, 3]` |
| 13 | VLM usage is selective | CLOSED | Measured 0/7 (digital), 0/4 (mixed), 1/1 (scan), 1/2 (scan, budget-capped); budget always `< page_count` for multi-page docs |
| 14 | Resource limits are enforced | CLOSED | `max_pages`, `raster_dpi` 36–600, `max_tiles`, `total_timeout_s`, sequential processing; `temp_files_cleaned == temp_files_created` in all runs |
| 15 | Existing image pipeline remains functional | CLOSED | `uvie_analyze_image` → legacy keys + perception 2.0 (6 regions); `uvie_perceive` → graph 7 nodes; `uvie_tile_image` → 1 |
| 16 | Existing MCP contracts remain compatible | CLOSED | No tool removed/renamed; no new required args; `analyze_image` still `vlm_policy="always"`; 255 tests pass |
| 17 | Regression tests pass | CLOSED | `ruff check` 0, `ruff format` clean, `mypy` 0 (68 files), `pytest` 255 passed |
| 18 | Real-world PDF tests are completed | CLOSED (with caveat) | Two genuine PDFs (25 and 14 pages) plus two derived image-only PDFs. No genuine scanner output exists in this project — see G-06 |
| 19 | Performance is measured | CLOSED | Wall time, per-page timing and sampled peak RSS for all 4 cases (`PHASE_16_2_PERFORMANCE.md`) |
| 20 | Documentation is complete | CLOSED | All 7 required files rewritten from measured data |

## Open gaps (pre-existing, unchanged by 16.2)

### G-01 — Tiling is planned, not executed · OPEN

`_run_unified_pipeline` records `tile_count` / `max_tiles` from `TilingEngine.plan()` but
never sends tiles to the VLM. `max_tiles` therefore bounds a plan, not inference. Carried
over from Phase 16.1; requires a separate tile-to-model loop.

### G-02 — JobQueue / CacheManager not wired into the PDF flow · DEFERRED

Both primitives exist and are exercised by `benchmarks/validate_upgrades.py`. Wiring them
into `uvie_analyze_pdf` would change the synchronous MCP tool contract, which 16.2 must
preserve. Deferred to a jobs-focused phase.

### G-03 — OCR preprocessing is not adaptive · OPEN

`TesseractOCRAdapter` runs with fixed settings; it does not deskew, binarize or upscale based
on measured image quality, even though `OpenCVLayoutAnalyzer` already reports skew and edge
density. Pre-existing.

### G-04 — Document audit text-granularity mismatch · OPEN

`uvie_audit_document` compares at line granularity while this pipeline emits per-span
blocks, so overlap reporting is coarser than the evidence. Pre-existing, unrelated to the
PDF path.

### G-05 — `uvie_analyze_video` returns `MODEL_NOT_CONFIGURED` · OPEN

Video was explicitly out of scope for 16.2 and was not implemented.

## Gaps specific to 16.2 (accepted limitations)

### G-06 — No genuine scanner asset · OPEN (environmental)

No scanned PDF exists in this project. The scanned path was exercised with image-only PDFs
rasterized from real SET-3 pages at 200 dpi. This proves the branch works but does not cover
scanner-specific artefacts (JPEG noise, skew, uneven illumination). Documented rather than
simulated as if real.

### G-07 — Document deadline cannot interrupt an in-flight VLM call · OPEN (by design)

`total_timeout_s` is checked between pages. A single slow page can overrun it, bounded only
by `models.ollama.timeout_seconds` (180 s). Interrupting mid-call would need a cancellable
adapter; deliberately not added.

### G-08 — Classification semantics unchanged, so logo pages are "mixed" · ACCEPTED

`_classify_page` treats any image + text page as `mixed`. Word-exported papers with a school
logo therefore take the image pipeline (2 of 25 pages, measured 0.72 s total). Changing this
would alter Phase 16.1 behaviour and was out of scope.

### G-09 — Complexity score cannot rank identical rasters · ACCEPTED

The two scanned pages scored exactly 0.5508 because their raster statistics matched
(0.5508 → both full-page images). Ties are broken by page order, and the budget still
prevents sending both. A content-aware score would need VLM or OCR feedback, defeating the
purpose of a cheap pre-filter.

### G-10 — No concurrency or multi-client testing · DEFERRED

The pipeline is sequential by design and only tested as such. Simultaneous PDF requests
would contend for one Ollama instance; that behaviour is unmeasured.

### G-11 — Documents larger than 25 pages untested · DEFERRED

The largest real asset is 25 pages. `max_pages` exists as the guard, but throughput beyond
25 pages was not measured.
