# Phase 16.2 — Test Results

All results below were produced by running the commands shown; no result is estimated.

## Gate summary

| Gate | Command | Result |
|---|---|---|
| Lint | `python -m ruff check src tests` | `All checks passed!` (0 errors) |
| Format | `python -m ruff format src tests` | `119 files left unchanged` |
| Types | `python -m mypy src` | `Success: no issues found in 68 source files` |
| Tests | `python -m pytest -q` | **255 passed, 3 warnings** in 13.64 s |
| Benchmark | `python benchmarks/run_benchmark.py` | `Cases: 8, Passed: 8, Pass rate: 100.0%` |
| Upgrade validation | `python benchmarks/validate_upgrades.py` | 8 blocks returned (image_quality, layout, tiling, pdf_ingestion, image_comparison, job_queue, …) |
| Doctor | `python -m uvie.cli doctor` | `config: ok`, `tesseract: available`, `ollama: reachable`, `path_validation: ok` |

Environment: Python 3.12.10, Windows 11 (10.0.26300), 2 physical / 4 logical cores,
7.70 GB RAM (0.71 GB free at measurement time), Ollama `qwen2.5vl:3b` at
`http://127.0.0.1:11434`, `models.ollama.timeout_seconds = 180`.

The three warnings are third-party only: Starlette/httpx deprecation, `fitz` deprecation,
and an intentional Pillow decompression-bomb warning in an existing pixel-limit test.

## New tests

`tests/unit/test_mcp_analyze_pdf.py` — 36 tests. Fixtures are synthetic PDFs generated with
PyMuPDF at test time (no checked-in binaries, no fabricated expectations). Fake image and
document services keep the tests hermetic (no Ollama, no Tesseract), while the deterministic
geometry stage still runs OpenCV on real rasterized pixels.

| Area | Tests |
|---|---|
| Digital pages | `test_digital_pdf_uses_native_extraction` — native blocks only, `pdf_native` provenance, `pdf_points` coordinates, **zero image-service calls** |
| Scanned pages | `test_scanned_pdf_uses_image_pipeline_and_ocr` — perception schema 2.0, regions present, OCR called, VLM selected |
| Mixed pages | `test_mixed_pdf_hybrid_processing_keeps_provenance` — native + pipeline text, **OCR not called** |
| Multi-page | `test_multipage_classifications_and_page_order` (digital/scanned/mixed in one file), `test_page_range_processes_only_selected_pages`, `test_max_pages_bound_applied`, `test_out_of_range_page_is_reported_not_crashed` |
| Selective VLM | `test_vlm_is_selective_on_multi_page_document` (1 ≤ VLM pages < 6), `test_explicit_budget_is_capped_below_page_count`, `test_zero_budget_disables_vlm`, `test_threshold_above_all_scores_skips_vlm`, `test_question_selects_one_page_even_when_page_is_digital` |
| Helper units | `test_vlm_budget_helper_rules`, `test_complexity_score_is_bounded_and_monotonic` |
| Argument validation | `test_invalid_arguments_rejected` × 8 cases (`max_pages`, `raster_dpi` low/high, `max_tiles`, negative timeout, negative VLM budget, threshold > 1 / < 0) |
| Failures | missing file → `FILE_NOT_FOUND`; non-PDF → `INVALID_ARGUMENT`; outside roots → `PATH_NOT_ALLOWED`; corrupt → `PDF_PARSE_FAILED`; encrypted → `PDF_PARSE_FAILED`; preparation failure per page; OCR failure; VLM failure; document deadline |
| Resource safety | temp files created = cleaned; nothing written into the source directory; source PDF bytes unchanged |
| Contract | schema lists all 9 properties with only `source` required; 11 tools still listed |

`tests/unit/test_config_allowed_roots.py` — 14 tests: both env names, canonical precedence,
`config.yaml` with env override, 7 `parse_roots` formats, `accepted_root_env_names`, doctor
JSON with and without roots.

`tests/unit/test_pdf_ingestor.py` — +2 tests: scanned page `image_area_ratio == 1.0`,
digital page `== 0.0`.

Total new tests: 52. Baseline was 203 → now 255.

## Real-world PDF tests

| Asset | Pages | Classification | Status |
|---|---|---|---|
| `SET1_digital.pdf` (real Word export) | 25 | 23 digital, 2 mixed | `completed`, 0 failed, 0 skipped |
| `SET3.pdf` (real question paper) | 14 | 14 mixed | `completed`, 0 failed, 0 skipped |
| `SET3_scanned_p1.pdf` (derived, image-only) | 1 | 1 scanned | `completed`, VLM page [1] |
| `SET3_scanned_2p.pdf` (derived, image-only) | 2 | 2 scanned | `completed`, VLM page [1] of 2 |

Observed behaviour worth noting:

- **Digital path is genuinely native.** In `SET1_digital.pdf` the 23 digital pages reported
  `processing_profile: native_text_only` and 0.0 ms of page processing; only the 2 mixed
  pages were rasterized (245.4 ms and 150.9 ms).
- **Mixed page scores stay below threshold.** SET-3 scores ranged 0.1042–0.2542 against a
  0.45 threshold, so no page was sent to the VLM — native text is authoritative and the
  semantic summary would add no new text channel. This is the intended outcome, not a
  failure to route.
- **Scanned page is routed.** The derived scanned page scored 0.5508 (full-page image), was
  selected (`visual complexity 0.55 >= threshold 0.45`), and produced a model claim:
  *"The image is a scanned document titled 'CHENNAI SAHODAYA SCHOOLS COMPLEX.' …"*.
- **Budget rule holds.** The 2-page scanned document scored both pages at 0.5508 but the
  budget was 1, so page 2 recorded `VLM budget of 1 page(s) exhausted by higher-complexity
  pages` instead of a vague skip reason.
- **No temp leakage.** Created = cleaned in every run (25/25, 14/14, 1/1, 2/2) and the source
  directory listing was unchanged in tests.

## Backward compatibility

Runtime checks against the default server registry (`work/bench_16_2/runtime_compat.py`):

```
tools: 11
analyze_image: completed legacy_keys=['api_version','findings','limitations','measurements',
              'request_id','summary','task'] perception_schema=2.0 regions=6
perceive:      completed schema=2.0 vlm={'policy':'always','used':True} graph_nodes=7
tile_image:    completed 1
missing_pdf:   error FILE_NOT_FOUND
restricted:    error PATH_NOT_ALLOWED
```

`uvie_analyze_image` returns the same legacy `AnalysisResult` keys plus the additive
`perception` block; its `perception.vlm` now reports `{'policy': 'always', 'used': True}`.
No existing test required a behavioural change — only the tool-count assertion moved from 10
to 11.

## Not tested / not claimable

- Genuine scanner output (no real scan exists in this project; scanned assets are derived).
- Concurrent PDF requests and their VLM contention (the design is sequential by intent).
- Documents larger than 25 pages.
- `total_timeout_s` interrupting an in-flight VLM call — the budget is checked between
  pages only, so a single slow page can exceed it (bounded by the 180 s Ollama timeout).
