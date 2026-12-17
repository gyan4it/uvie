# Phase 16.2 — Implementation

## Files changed

| File | Change |
|---|---|
| `src/uvie/adapters/mcp/tools.py` | New `uvie_analyze_pdf` tool + handler; selective-VLM helpers; `_run_unified_pipeline` options (`run_ocr`, `vlm_policy`, `max_tiles`, `vlm_reason`); error mapping for `FileNotFoundError` / `ValueError` |
| `src/uvie/media/pdf_ingestor.py` | `_image_area_ratio(page)` and per-page `image_area_ratio` field |
| `src/uvie/application/config_loader.py` | Public `parse_roots()`, `accepted_root_env_names()`, canonical/legacy env handling |
| `src/uvie/adapters/mcp/server.py` | Allowed-roots fallback now uses `parse_roots` (JSON/semicolon/comma) |
| `src/uvie/cli.py` | `doctor` reports `allowed_roots_env_vars_set` and `allowed_roots_accepted_names` |
| `tests/unit/test_mcp_analyze_pdf.py` | New — 36 tests |
| `tests/unit/test_config_allowed_roots.py` | New — 14 tests |
| `tests/unit/test_pdf_ingestor.py` | +2 tests for `image_area_ratio` |
| `work/bench_16_2/` | Measurement harness and raw JSON results (not packaged) |

## Step 1 — PDF input integration

`uvie_analyze_pdf` is registered in `ALL_TOOLS` and dispatched in `call_tool`. Input
handling order is deliberate:

1. Parse and validate the numeric arguments → `INVALID_ARGUMENT`.
2. `resolve_allowed_path(source, self._allowed_roots)` → `PATH_NOT_ALLOWED`.
3. Existence / is-file / `.pdf` suffix checks → `FILE_NOT_FOUND` / `INVALID_ARGUMENT`.
4. `PdfIngestor().ingest(...)` → `PDF_PARSE_FAILED` on corrupt or password-protected files.

Every failure path returns a structured MCP error through `_map_exception`; no traceback
reaches the client.

## Step 2 — Configuration consistency

Root cause: the loader accepted only `UVIE_SECURITY__ALLOWED_INPUT_ROOTS` (pydantic
double-underscore convention), the MCP server fallback accepted only a semicolon string
under `UVIE_ALLOWED_INPUT_ROOTS`, and `doctor` reported neither. Result: a correctly
configured server could still reject every path.

Fix: one shared `parse_roots()` used by all three call sites. It accepts a JSON array, a
semicolon list, or a comma list; both env names are read with the canonical name
precedence; `config.yaml` still works and env still overrides it. `UVIE_ALLOWED_INPUT_ROOTS`
remains supported as a documented legacy alias.

## Step 3 — PDF metadata

`PdfIngestor` returns document metadata (`format`, `title`, `author`, `creator`, `producer`,
`creationDate`, `modDate`, `encryption`), `page_count`, and the requested page selection.
The MCP result echoes it under `metadata`.

## Step 4 — Page classification

Per page the ingestor reports `page_type` ∈ {`digital`, `scanned`, `mixed`, `uncertain`},
`native_text`, `text_spans` (bbox, font, size, `pdf_points`), `image_count`,
`drawing_count`, and the new `image_area_ratio`. Classification semantics were **not**
changed: any page with both images and native text is `mixed`, so a Word-exported page with
a logo is `mixed` (measured: 2 of 25 pages in `SET1_digital.pdf`).

## Step 5 — Digital pages

Digital pages take the native path only: no rasterization, no OCR, no VLM. Text blocks are
emitted with `source: "pdf_native"`, `engine: "pymupdf"`, `coordinate_space: "pdf_points"`,
`confidence: null`, `status: "extracted"`. Measured cost: 0.0 ms/page beyond ingest.

## Step 6 — Scanned pages

Rasterize with PyMuPDF at `raster_dpi` (150 default) into a per-call temp directory, build a
`MediaAsset`, and run `_run_unified_pipeline` with `run_ocr=True`. The page inherits
regions, text blocks, measurements, relationships, fusion and graph from the unified
pipeline.

## Step 7 — Mixed pages

Same image pipeline with `run_ocr=False` — native text already supplies the text channel, so
duplicate OCR evidence is avoided. Native blocks are prepended to the page's `text_blocks`
with their provenance intact, and `perception["text_blocks"]` is updated to match.

## Step 8 — Page-level processing

Each page result carries `page_number`, `width`, `height`, `rotation`, `classification`,
`native_text`, `native_text_block_count`, `image_count`, `drawing_count`,
`image_area_ratio`, `processing_profile`, `complexity_score`, `perception`, `text_blocks`,
`vlm {policy, used, reason}`, `status`, `warnings`, `errors`, `timing_ms`.

`processing_profile` is one of:

- `native_text_only`
- `mixed+image_pipeline` / `mixed+image_pipeline+vlm`
- `scanned+image_pipeline` / `scanned+image_pipeline+vlm`
- `page_preparation_failed`, `<class>+failed`, `skipped_timeout`

Page order follows the ingestor's selected page order and is never re-sorted.

## Step 9 — Document-level aggregation

```json
{
  "schema_version": "2.0",
  "source": "...",
  "metadata": {...},
  "page_count": 25,
  "selected_pages": [...],
  "processed_pages": 25,
  "page_classifications": {"digital": 23, "scanned": 0, "mixed": 2, "uncertain": 0},
  "pages": [...],
  "overall_status": "completed",
  "failed_pages": [],
  "skipped_pages": [],
  "warnings": [],
  "errors": [],
  "vlm_usage": {"policy": "selective", "threshold": 0.45, "budget": 7,
                "pages_scored": 2, "pages_with_vlm": [], "selection": {}, "scores": {...}},
  "resource": {"sequential": true, "max_pages": 25, "raster_dpi": 150,
               "max_tiles": 8, "total_timeout_s": 600.0, "timeout_triggered": false,
               "temp_files_created": 2, "temp_files_cleaned": 2},
  "timing_ms": {"total_ms": 712.4},
  "summary": "..."
}
```

`overall_status` is `failed` when every processed page failed, `partial` when any page failed
or was skipped, otherwise `completed`.

## Step 10 — Resource management

- Pages are processed strictly sequentially; one VLM worker.
- `max_pages` bounds the page count and records a warning when it truncates.
- `raster_dpi` is validated to 36–600.
- `max_tiles` bounds the tiling plan (default 8).
- `total_timeout_s` (default 600) is a **cooperative document deadline**: the remaining
  pages are marked `skipped_timeout` and the document returns `partial`. It cannot interrupt
  a VLM HTTP call; that is bounded by `models.ollama.timeout_seconds` (180 s, measured in
  `config.yaml`).
- Every rasterized page is a temp file, deleted in a `finally` block; the per-call temp
  directory is removed if empty. Measured: 25/25, 14/14, 1/1 and 2/2 created = cleaned.
- The source PDF is never modified (test asserts byte equality).

## Step 11 — VLM routing

VLM cost is the dominant risk: one scanned page took 96 s. Routing is therefore explicit:

- `budget = min(max_vlm_pages or ceil(0.25 × pages), pages − 1)` — a multi-page document can
  never send all of its pages to the VLM.
- Scanned/mixed/uncertain pages are rasterized first, then scored from cheap Pillow signals
  (colourfulness, edge density, contrast, ink ratio) combined with `image_area_ratio`,
  `drawing_count` and native text length.
- Pages with `score ≥ vlm_threshold` (default 0.45) are selected highest-score first until
  the budget is exhausted.
- A `question` with no eligible page rasterizes and selects the first page only, so a
  semantic question still works on a text-only PDF.
- Every non-selected page records **why** it was skipped (below threshold vs budget
  exhausted), so the decision is auditable in the response.
- `_run_unified_pipeline` validates `vlm_policy` ∈ {`always`, `never`, `auto`}. The image
  tool keeps `always` (legacy behaviour); the PDF tool passes `never` or `auto`.

## Step 12 — Jobs and cache

Not wired into the PDF flow. `JobQueue` and `CacheManager` primitives already exist and are
still exercised by `benchmarks/validate_upgrades.py`, but adding them to the PDF path would
change the synchronous tool contract and is out of scope for 16.2. Recorded in the gap
register.

## Step 13 — MCP integration

`ALL_TOOLS` grows 10 → 11. The input schema documents `source` (required), `question`,
`page_range`, `max_pages`, `raster_dpi`, `max_vlm_pages`, `vlm_threshold`, `max_tiles`,
`total_timeout_s`. No existing tool was renamed, removed, or given a new required argument.

## Step 14 — Testing

52 new tests (36 PDF tool, 14 config, 2 ingestor). See `PHASE_16_2_TEST_RESULTS.md`.

## Step 15 — Real-world evidence

Real PDFs were staged into `C:\UVIE\workspace` (the only allowed root in this environment):

| Asset | Origin | Pages |
|---|---|---|
| `SET1_digital.pdf` | `work/qa/SET-1.pdf` from the DOCX project | 25 (23 digital, 2 mixed) |
| `SET3.pdf` | `QP ACCOUNTANCY (055) ... SET-3.pdf` | 14 (all mixed) |
| `SET3_scanned_p1.pdf` | page 1 of SET-3 rasterized to an image-only PDF (200 dpi) | 1 (scanned) |
| `SET3_scanned_2p.pdf` | pages 1–2 of SET-3 rasterized, image-only | 2 (scanned) |

The scanned assets are **derived** (no genuine scanner output exists in this project) and are
labelled as such in the performance report.
