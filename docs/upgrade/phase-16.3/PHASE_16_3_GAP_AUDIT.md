# Phase 16.3 — Gap Audit and Implementation Matrix

Status legend: `RESOLVED` (already complete, no work), `IMPLEMENT` (code change in this phase),
`VALIDATE` (behaviour exists, needs evidence), `DEFERRED` (explicitly out of scope),
`BLOCKED` (no asset/environment to prove it).

Baseline captured before any Phase 16.3 edit (2026-12-02, `C:\UVIE\uvie`, Python 3.12.10):

| Gate | Command | Baseline result |
|---|---|---|
| Ruff lint | `python -m ruff check src tests` | `All checks passed!` |
| Ruff format | `python -m ruff format --check src tests` | `119 files already formatted` |
| Mypy | `python -m mypy src` | `Success: no issues found in 68 source files` |
| Pytest | `python -m pytest -q` | `255 passed, 3 warnings in 13.56s` |

Note: `ruff check .` over the repository root reports 100 pre-existing findings in scratch
scripts (`test_*.py`, `work/`, `benchmarks/`, `docs/upgrade/phase-15.1/*.py`). Those files are
not part of the package (`[tool.ruff] src = ["src"]`, `[tool.pytest.ini_options] testpaths = ["tests"]`),
so the gates are scoped to `src tests`, matching the Phase 16.2 evidence. This scope is recorded
rather than silently changed.

## Gap-to-implementation matrix

| # | Phase 16.2 gap | Classification | Phase 16.3 workstream | Notes |
|---|---|---|---|---|
| G-01 | Tiling is planned, not executed (`max_tiles` bounds a plan, no inference) | **IMPLEMENT** | A | New tile-inference runner reusing `TilingEngine` and the single existing VLM worker |
| G-02 | JobQueue / CacheManager not wired into the PDF flow | **IMPLEMENT** (scoped: VLM cache only) + **DEFERRED** (JobQueue/PDF wiring) | Follow-up | `CacheManager` now backs VLM observation reuse keyed by input content hash, model id/digest, task, question, options and cache schema. JobQueue/PDF-flow wiring remains deferred per pack_22 `DEFERRED_SCOPE_REGISTER.md` |
| G-03 | OCR preprocessing is not adaptive | **IMPLEMENT** | B | Quality-driven decision engine; measured before/after comparison |
| G-04 | Document audit text-granularity mismatch | **IMPLEMENT** | C | Page/structural context, table cells, headers/footers, changed-content reporting |
| G-05 | `uvie_analyze_video` returns `MODEL_NOT_CONFIGURED` | **IMPLEMENTED** (bounded probe, not continuous perception) | A | Commit `32ebbe5` added a real ffprobe/ffmpeg probe, bounded frame sampling, per-frame VLM timeline and graceful no-VLM limitation. ADR-0007/0008 still forbid representing sparse sampling as continuous video perception |
| G-06 | No genuine scanner asset | **VALIDATED** (genuine scanner output) | E | Found the genuine 78-page image-only HP Scan PDF `BBL_2026e_0.pdf` (JPEG pages, no text layer) named as the source of the supplied brief. Live OCR-only run processed 30/30 pages, all `scanned`, no failures/skips, 13,701 OCR blocks |
| G-07 | Document deadline cannot interrupt an in-flight VLM call | **IMPLEMENT** (visibility) + **RESOLVED** (investigation) | D | `httpx` request has no safe mid-flight cancel surface exposed by the adapter; make overrun explicit and documented |
| G-08 | Logo pages classify as `mixed` | **RESOLVED** (accepted) | — | Unchanged by design; retained as accepted limitation |
| G-09 | Complexity score cannot rank identical rasters | **RESOLVED** (accepted) | — | Deterministic tie-break by page order retained |
| G-10 | No concurrency / multi-client testing | **VALIDATED** (mocked + live instrumented) + **DEFERRED** (real multi-client load) | Follow-up | `ToolRegistry.call_tool` serialises overlapping callers (lock); 3 mocked tests plus a live 4-thread run proved max in-flight 1 with all calls completed. Real multi-client load remains deferred by the sequential resource constraint (§9) |
| G-11 | Documents larger than 25 pages untested | **VALIDATED** (synthetic + genuine) | E | Derived 30-page digital PDF regression passes; genuine 78-page HP Scan PDF processed 30/30 pages with order 1..30 preserved, all `scanned`, 13,701 OCR blocks, no failures/skips |

## Workstream-specific gap matrix

### A — Actual VLM tile inference

| Requirement (spec §4) | Status before | Plan |
|---|---|---|
| Reuse existing adaptive tiling | Present (`TilingEngine`) | Reuse unchanged |
| Enforce configured max tile count | Partially (plan cap only) | Cap executed tiles with same parameter |
| Preserve original dimensions | Yes | Carry `source_dimensions` in result |
| Preserve tile source coordinates/offsets | Plan only | Emit mapped boxes and tile ordinals |
| Send tiles sequentially to existing local VLM | Not done | Sequential loop over the single `ImageAnalysisService` worker |
| Retain only aggregation data | N/A | Per-tile: summary, mapped regions, status, timing |
| Map tile regions to original coordinates | Mapping helper exists, unused | `TilingEngine.map_box` applied to every region |
| Handle overlap between adjacent tiles | Not done | Overlap-aware plan already used; dedup below |
| Detect/suppress duplicate regions | Not done | IoU-based suppression within overlap band |
| Preserve tile and source provenance | Not done | `source: vlm_tile`, `tile_id`, `tile_box`, `method` |
| Record successful/failed/skipped tiles | Not done | `tiles[]` with explicit status |
| Partial results on tile failure | Not done | Continue after failure; keep successful tiles |
| One VLM worker, no second framework | Yes | Same `ImageAnalysisService` instance |

### B — Adaptive OCR preprocessing

| Requirement (spec §5) | Status before | Plan |
|---|---|---|
| Use measured quality to decide | Not done | `ImageQualityAnalyzer` metrics drive the decision |
| Do not apply every operation blindly | Not done | Operation list chosen per measured signal |
| Preserve original as source of truth | Partially (`basic` mode) | Original file never modified; transform is in-memory |
| Record applied transformations | Only for `basic` | Explicit `applied` / `skipped` decision record |
| Preserve coordinate mapping | Not recorded | Identity scale record + explicit note for resize |
| Compare OCR results when practical | Not done | Optional baseline vs preprocessed comparison, measured |
| Avoid degrading readable text | Not done | Preprocessing skipped when quality signals are already good |
| Safe fallback to original | Implicit | Explicit fallback flag when preprocessing raises |
| No unmeasured claims | — | Report measurable counts only |

### C — Document recreation audit alignment

| Requirement (spec §6) | Status before | Plan |
|---|---|---|
| Preserve page and structural context | Lost (flat line list) | Page-tagged source items with structural kind |
| Handle table-cell text without loss | Included but unlabelled | Separate `table_cell` kind, retained in comparison |
| Avoid granularity-only false mismatches | Fails by design | Normalize + compare at both span and page-text level |
| Preserve meaningful differences | Yes | Keep missing/extra, add `changed` |
| Report missing / additional / changed separately | Missing + extra only | Add `changed` list |
| Retain existing output fields | Yes | Keep `source_line_count`, `missing_count`, `extra_count`, samples, status |
| Tests with paragraphs/tables/headers/footers | Partial | New dedicated test module |

### D — Timeout and cancellation reliability

| Requirement (spec §7) | Status before | Plan |
|---|---|---|
| Investigate actual client lifecycle | Not done | Read `OllamaAdapter`: `httpx.Client`, blocking `post`, `httpx.Timeout` per request |
| Safe cancellation supported? | Unknown | No hook exposed; `httpx` timeout aborts the request at the socket level |
| Implement cancellation if supported | — | Not implemented (would require a cancellable worker) |
| Record cancellation separately | No | `cancelled` counter kept at 0, documented as unsupported |
| Preserve completed page results | Yes | Existing behaviour retained |
| Make deadline overruns visible | Partially (`timed_out`) | Add measured overrun in ms and per-page reason |
| No simulated cancellation | — | Explicitly not simulated |

### E — Validation expansion

| Case | Status before | Plan |
|---|---|---|
| Digital PDFs | Done (25 pages) | Re-run, extend to >25 pages derived doc |
| Mixed PDFs | Done (14 pages) | Re-run |
| Derived scanned PDFs | Done | Re-run + tiled variant |
| High-resolution images | Not done | Add ≥ 2000 px asset, tile inference |
| Complex pages with tables/diagrams | Partially | Real SET-3 pages |
| Tiled visual analysis | **Not done** | New measurement |
| Partial tile failure | **Not done** | Injected failure test + integration |
| OCR preprocessing | **Not done** | Before/after measured comparison |
| Document audit with tables | Partial | Real SET-1/SET-3 pair + synthetic fixture |
| VLM timeout / unavailable model | Partial | Fake-adapter tests (no real model required) |
| Temporary-file cleanup | Done (counts) | Extend to tile crops |
| Page ordering / partial failures | Done | Re-verify with new fields |
| >25 pages | **Not done** | Derived 30-page document |
| Genuine scanner | **BLOCKED** | Record as dependency, do not simulate as real |

## Affected files (planned, smallest safe change)

| File | Change |
|---|---|
| `src/uvie/application/tile_inference.py` | **New** — sequential tile runner, coordinate mapping, overlap dedup, provenance |
| `src/uvie/intelligence/ocr/preprocessing.py` | **New** — quality-driven preprocessing decision + apply |
| `src/uvie/intelligence/ocr/tesseract_adapter.py` | Add `adaptive` preprocessing mode; record applied ops and fallback |
| `src/uvie/application/document_recreation_audit.py` | Page/structural-aware text comparison; `changed` reporting; keep legacy fields |
| `src/uvie/adapters/mcp/tools.py` | Wire tile inference into image + PDF paths; deadline overrun visibility; schema additions (optional only) |
| `tests/unit/test_tile_inference.py` | **New** |
| `tests/unit/test_ocr_preprocessing.py` | **New** |
| `tests/unit/test_document_audit_granularity.py` | **New** |
| `tests/unit/test_mcp_analyze_pdf.py` | Extend for tile inference, overrun, cleanup |
| `tests/unit/test_mcp_tools.py` | Backward-compat assertions for new optional args |

Backward-compatibility constraints honoured: no tool removed or renamed; no new **required**
argument; `uvie_analyze_image` keeps `vlm_policy="always"` and its legacy result keys; the
perception schema stays `2.0`; `uvie_perceive` and `uvie_analyze_pdf` keep their existing fields.

## Scoped follow-up: G-02 VLM cache and G-10 mocked concurrency (2026-12-17)

Scope was limited to the two safe items permitted by `pack_22` `DEFERRED_SCOPE_REGISTER.md`:
evaluate VLM cache integration (no JobQueue/PDF-flow wiring) and add mocked concurrency
tests (no real multi-client load).

- **G-02 (VLM cache only)** — `ImageAnalysisService` accepts an optional `CacheManager`
  (`cache=None` default, so existing callers are unchanged). Successful VLM observations
  without structured findings/evidence are cached and reused only when every key component
  matches: cache schema, prompt version, task, question, options, adapter/model identity
  (`OllamaAdapter.cache_identity()` includes `model_id` and the `/api/tags` model digest when
  reachable), and input content SHA-256. Corrupt/mismatched cache payloads are skipped and
  fall back to the adapter. `build_default_server()` and `create_default_app()` construct
  the cache from `processing.cache_enabled` / `processing.cache_dir` (default
  `~/.uvie/vlm_cache`). No JobQueue or PDF job-flow wiring was added; that remains deferred.
- **G-10 (mocked concurrency only)** — `ToolRegistry.call_tool` wraps dispatch in a
  `threading.Lock`, serialising overlapping callers to match the single-VLM-worker resource
  constraint. New `tests/unit/test_concurrency_safety.py` uses fake services (no network,
  no real VLM) to assert: concurrent visual-question calls never exceed 1 in flight, concurrent
  PDF calls do not overlap VLM calls, and the lock is released after an error. No real
  multi-client load was executed; that remains deferred.
- **Repository integrity** — `.gitignore` line `models/` was unintentionally ignoring the
  source package `src/uvie/adapters/models/` (`ollama_adapter.py`, `__init__.py`), so the
  package was absent from git. Added `!src/uvie/adapters/models/` and tracked both files.

Gates after this follow-up (measured 2026-12-17, `.venv`, Python 3.12.10):

| Gate | Command | Result |
|---|---|---|
| Ruff lint | `python -m ruff check src tests` | `All checks passed!` |
| Ruff format | `python -m ruff format --check src tests` | `130 files already formatted` |
| Mypy | `python -m mypy src` | `Success: no issues found in 71 source files` |
| Pytest | `python -m pytest -q` | `373 passed, 3 warnings in 22.45s` |

## Live validation on the user-supplied PDF (2026-12-17)

The user supplied `BIHAR_BUILDING_BYELAWS_2026_EXECUTIVE_SUMMARY.pdf` and asked for live tests of
G-06, G-02 and G-10. The asset was copied into the allowed root `C:/UVIE/workspace/_opencode_tmp/`
and examined with PyMuPDF before any tool call.

- **Asset characterisation** — 4 pages, 595x842 pt, PDF 1.4, all pages with native extractable
  text (4149 / 4852 / 5115 / 4040 chars) and **zero page images**. Live `uvie_analyze_pdf`
  reported `page_count=4`, `processed_pages=4`, `classifications={digital:4}`, all pages
  `native_text_only`, no failures/skips/errors, VLM budget 0. This is a **digital PDF**, not a
  scanner capture, so it cannot itself satisfy G-06 — but it names the genuine scan validated below.
- **G-02 (live VLM cache)** — with Ollama `qwen2.5vl:3b` running, two identical
  `uvie_visual_question` calls on `C:/UVIE/workspace/v6-scan/v6-p001.png` completed: first
  **68,626 ms** (real CPU VLM inference), second **28 ms**. Both returned the same summary
  (`"Digital Saaksharta"`). Exactly one cache entry was written under `~/.uvie/vlm_cache`,
  containing the expected serialised observation keys. This demonstrates real cache reuse,
  not just the mocked unit test. JobQueue/PDF-flow wiring remains deferred.
- **G-10 (live concurrency)** — four threads called the real `ToolRegistry.call_tool` with an
  instrumented VLM stub (0.25 s simulated latency) to stay within the RAM ceiling. Result:
  `vlm_calls=4`, `max_in_flight=1`, all four `status=completed`, no errors, elapsed 1.02 s
  (4 x 0.25 s = exactly serial). Real multi-client load remains deferred.
- **G-06 (scanned-parser robustness only)** — live `uvie_analyze_pdf` on the **derived**
  image-only fixture `SET3_scanned_p1.pdf` (`max_vlm_pages=0`) reported `classification=scanned`,
  processing profile `scanned+image_pipeline`, 1/1 pages processed, no failures, and OCR text
  blocks from Tesseract with measured confidence (e.g. `CHENNAI` 92, `SAHODAYA` 91,
  `SCHOOLS` 96) plus CV-measured regions. The asset is explicitly documented as rasterised
  (`PHASE_16_2_IMPLEMENTATION.md`), so per `DEFERRED_SCOPE_REGISTER.md` this is **not** genuine
  scanner validation of that derived fixture. However, the brief names its source as
  `BBL_2026e_0.pdf`, and that original was located on the user's Desktop.
- **G-06 (genuine scanner output — now VALIDATED)** — the located `BBL_2026e_0.pdf` was verified
  with PyMuPDF: PDF 1.7, `creator: HP Scan`, `producer: iLovePDF`, 78 pages, each with exactly one
  1241x1754 **JPEG** page image and **zero native text characters** — genuine scanner output, not
  a rasterised fixture. Copied into the allowed root, live `uvie_analyze_pdf` with
  `max_pages=30, max_vlm_pages=0` processed **30/30** pages: all `scanned`, profile
  `scanned+image_pipeline`, order 1..30 preserved, **13,701** OCR text blocks, no
  failures/skips/errors, VLM budget 0. A 2-page run produced 376 / 620 OCR blocks with
  334 / 615 `ocr_detected`. This satisfies G-06 without simulation.
- **Safety** — Ollama was started for the live VLM work and, after the first inference, the
  measured free RAM fell to **739 MB / 7884 MB (CRITICAL)** with `llama-server` at 2339 MB.
  The model was unloaded immediately (`ollama stop qwen2.5vl:3b`); health recovered to
  **4054 MB free (48.6%)**. The VLM was not reloaded for the scan test; OCR-only validation
  kept the 30-page run at **3491 MB free (OK)**. The Ollama server I started was stopped
  afterwards. No unrelated tooling was stopped. Real multi-client load was therefore not
  attempted.
