# Phase 16.2 — Progress Log

Chronological record of what was actually executed, including the correction of an
incorrect completion claim.

## 1. Baseline (before 16.2)

- `ruff check src tests` → 0
- `ruff format --check src tests` → clean
- `mypy src` → 0 (68 files)
- `pytest -q` → 203 passed
- `benchmarks/run_benchmark.py` → 8/8

Phase 16.1 (unified image pipeline in `uvie_analyze_image`) was already complete with docs
in `docs/upgrade/phase-16.1/`.

## 2. Initial 16.2 implementation

- Added `uvie_analyze_pdf` to `ALL_TOOLS` (10 → 11), dispatch in `call_tool`, and
  `_handle_analyze_pdf`.
- Added `run_ocr` flag to `_run_unified_pipeline` so mixed pages skip duplicate OCR.
- Updated the tool-count test.
- Verified a real 14-page PDF end to end (14/14 mixed, 0 errors, `completed`).

## 3. Spec-vs-reality audit (completion claim withdrawn)

The user asked for genuine completion against the spec. The audit produced a gate table
showing roughly 80% coverage with three hard gaps:

1. No selective VLM routing — every scanned/mixed page would invoke the model.
2. No bounds on VLM pages, tiles or document time.
3. No Phase 16.2 test suite and no measured timing/RSS; the docs contained estimated claims.

The earlier "COMPLETE" statement was explicitly retracted.

Decision taken (user's choice): close all gaps properly — selective routing, bounds, full
test suite, real digital and scanned runs, then rewrite the seven docs from measurements.

## 4. Gap closure work

**Ingestor** — added `_image_area_ratio(page)` and the per-page `image_area_ratio` field
(clipped bbox coverage, capped at 1.0).

**Routing helpers** — `VLM_COMPLEXITY_THRESHOLD = 0.45`, `VLM_MAX_PAGE_FRACTION = 0.25`,
`_raster_complexity_signals()` (Pillow only, ≤256 px thumbnail: colourfulness, edge density,
contrast, ink ratio), `_vlm_complexity_score()` (0.30 image area, 0.30 colour, 0.15 vectors,
0.15 sparse text, 0.10 edges), `_vlm_page_budget()`, `_select_vlm_pages()`.

**Pipeline options** — `_run_unified_pipeline` gained `vlm_policy` (`always` / `never` /
`auto`, validated), `max_tiles`, and `vlm_reason`; it now emits
`perception["vlm"] = {policy, used, reason}`. A duplicate `colors` measurement append was
removed.

**Handler rewrite** — three phases: (A) rasterize and score preparation, (B) budget and
selection, (C) per-page processing with a cooperative deadline and `finally` cleanup.
Aggregation gained `vlm_usage`, `resource`, `timing_ms.total_ms`, page-tagged `errors`,
`failed_pages`, `skipped_pages`, and `partial` / `failed` statuses.

**Argument validation** — explicit `INVALID_ARGUMENT` for `max_pages < 1`,
`raster_dpi ∉ [36, 600]`, `max_tiles < 1`, negative timeouts or VLM budget, and threshold
outside `[0, 1]`. `_map_exception` maps `FileNotFoundError` and `ValueError`.

**Config consistency** — public `parse_roots()` (JSON / semicolon / comma),
`accepted_root_env_names()`, canonical `UVIE_SECURITY__ALLOWED_INPUT_ROOTS` wins over the
legacy `UVIE_ALLOWED_INPUT_ROOTS`; the MCP server fallback uses the same parser; `doctor`
reports the env vars that are set and the accepted names.

## 5. Tests

- `tests/unit/test_mcp_analyze_pdf.py` — 36 tests over synthetic digital / scanned / mixed /
  multi-page PDFs, selective routing, eight invalid-argument cases, five failure modes,
  resource safety, page ranges and contract shape.
- `tests/unit/test_config_allowed_roots.py` — 14 tests over env precedence, `parse_roots`
  formats and doctor output.
- `tests/unit/test_pdf_ingestor.py` — 2 tests for `image_area_ratio`.
- One routing test initially failed (`test_question_selects_one_page_even_when_page_is_digital`)
  because a digital page with a question was short-circuited to the native path. Fixed by
  allowing a rasterized digital page to go through the image pipeline when the question
  fallback selected it, while still marking unscored digital pages native-only.
- A lint pass rejected a `random.Random` fixture (S311); replaced with deterministic index
  arithmetic so fixtures are byte-stable.

## 6. Measurements

`work/bench_16_2/measure.py` calls the real tool via `build_default_server()` and samples
RSS every 250 ms.

| Case | Wall | Peak RSS | VLM |
|---|---|---|---|
| real digital 25 pages | 718.2 ms | 116.1 MB | 0 / 7 |
| real mixed 14 pages | 4,302.0 ms | 155.7 MB | 0 / 4 |
| derived scan 1 page | 96,376.8 ms | 170.6 MB | 1 / 1 |
| derived scan 2 pages | 21,650.2 ms | 249.0 MB | 1 / 1 |

The 96 s / 19 s difference between runs was identified as Ollama cold-start model loading,
not page complexity.

## 7. Final gates

```
ruff check src tests      → All checks passed!
ruff format src tests     → 119 files left unchanged
mypy src                  → Success: no issues found in 68 source files
pytest -q                 → 255 passed, 3 warnings (third-party only)
benchmarks/run_benchmark  → Cases: 8, Passed: 8, Pass rate: 100.0%
uvie doctor               → config ok, tesseract available, ollama reachable,
                            path_validation ok
```

Runtime backward compatibility (`work/bench_16_2/runtime_compat.py`): 11 tools;
`analyze_image` legacy keys intact with `perception.vlm = {policy: always, used: true}`;
`perceive` graph 7 nodes; `tile_image` ok; missing PDF → `FILE_NOT_FOUND`;
restricted path → `PATH_NOT_ALLOWED`.

## 8. Documentation

All seven required files rewritten from measured evidence. Remaining gaps (tiling not
executed, job/cache not wired, adaptive OCR, audit granularity, video, derived-scan caveat)
are recorded in `PHASE_16_2_GAP_REGISTER.md` rather than smoothed over.

## 9. Stop point

Phase 16.2 ends here. Phase 16.3 was not started and video was not implemented, per the
spec's execution control.
