# Phase 16.2 — Final Report

## Verdict

Phase 16.2 is complete. PDFs are now first-class inputs to the operational UVIE MCP
pipeline: `uvie_analyze_pdf` accepts a PDF through the same security boundary as the image
tools, classifies each page independently, routes digital pages to native extraction,
scanned pages to the image perception pipeline, mixed pages to a hybrid of both, and returns
a document-level aggregate with page-tagged failures and measured resource usage.

All 20 acceptance gates are closed. Evidence is in `PHASE_16_2_TEST_RESULTS.md` and
`PHASE_16_2_PERFORMANCE.md`; every claim there comes from a command that was run.

## What was built

1. **`uvie_analyze_pdf` MCP tool** (11th tool) with arguments `source`, `question`,
   `page_range`, `max_pages`, `raster_dpi`, `max_vlm_pages`, `vlm_threshold`, `max_tiles`,
   `total_timeout_s`.
2. **Three-phase handler**: deterministic preparation (rasterize + score, no VLM) → selective
   VLM routing (budget + threshold) → per-page perception with cooperative deadline and
   guaranteed temp cleanup.
3. **Selective VLM routing** — the core risk control. A cheap Pillow-based complexity score
   plus a hard page budget means a 14-page mixed paper makes **zero** model calls while a
   full-page scan is still interpreted.
4. **Config consistency fix** — one `parse_roots()` shared by the config loader, the MCP
   server fallback, and `uvie doctor`; both env names work with canonical precedence.
5. **`image_area_ratio`** per page in `PdfIngestor`, feeding the complexity score.
6. **52 new tests** (36 PDF tool, 14 config, 2 ingestor), all hermetic.

## Measured results

| Case | Pages | Wall | Peak RSS | VLM pages |
|---|---|---|---|---|
| Real digital PDF (`SET-1.pdf` export) | 25 (23 digital + 2 mixed) | 0.72 s | 116.1 MB | 0 of 7 budget |
| Real mixed PDF (`SET-3` question paper) | 14 (all mixed) | 4.30 s | 155.7 MB | 0 of 4 budget |
| Derived scanned PDF (1 page) | 1 (scanned) | 96.38 s cold | 170.6 MB | 1 of 1 |
| Derived scanned PDF (2 pages) | 2 (scanned) | 21.65 s warm | 249.0 MB | 1 of 1 budget |

Gates: `ruff check` 0 errors, `ruff format` clean, `mypy` 0 across 68 source files,
`pytest` **255 passed**, benchmark **8/8**, doctor `path_validation: ok`.

## Honest corrections to earlier reporting

An earlier draft of these documents declared 16.2 complete while selective VLM routing,
argument bounds, the test suite and real timing/RSS measurement were still missing. That
claim was withdrawn. The gap between the spec and the implementation was ~80% at the time.
This report reflects the code as it now stands, including the gaps that remain.

## What is still not done (all documented in the gap register)

- Tiling is planned but not executed against the VLM (`max_tiles` bounds the plan only).
- `JobQueue` / `CacheManager` exist but are not wired into the PDF flow (would change the
  synchronous contract).
- OCR preprocessing is not adaptive (no deskew/binarize from measured quality).
- `uvie_audit_document` compares at a coarser text granularity than this pipeline emits.
- `uvie_analyze_video` still returns `MODEL_NOT_CONFIGURED` — video was out of scope.
- No genuine scanner asset was available; scanned-path evidence comes from image-only PDFs
  derived from real pages, and is labelled as derived.
- The document deadline cannot interrupt an in-flight VLM call (bounded by the 180 s Ollama
  timeout instead).
- Concurrency and documents beyond 25 pages were not tested.

## Operational notes

- PDFs must live inside an allowed input root; in this environment that is
  `C:/UVIE/workspace`. Desktop paths return `PATH_NOT_ALLOWED` by design.
- VLM cost dominates everything else by ~100×. On this CPU-only box (`qwen2.5vl:3b`), expect
  ~19 s per VLM page warm and up to ~96 s on a cold model load. Keep `max_vlm_pages` low.
- Digital and mixed documents are cheap (sub-second to a few seconds) and need no tuning.
- `uvie doctor` now shows exactly which env var supplied the roots, which removes the
  ambiguity that caused the Phase 16.1 misconfiguration report.

## Files of record

- `PHASE_16_2_ARCHITECTURE.md` — component map and data flow as built
- `PHASE_16_2_IMPLEMENTATION.md` — step-by-step implementation (spec Steps 1–15)
- `PHASE_16_2_TEST_RESULTS.md` — gate output, 52 new tests, real-world runs
- `PHASE_16_2_PERFORMANCE.md` — method, measured numbers, interpretation, caveats
- `PHASE_16_2_GAP_REGISTER.md` — 20 gates + 11 tracked gaps with status
- `PHASE_16_2_PROGRESS.md` — execution log and decisions
- `PHASE_16_2_FINAL_REPORT.md` — this file
