# Phase 16.2 — Architecture: Unified PDF Perception Pipeline

## Scope

Integrate native PDF ingestion and page-level perception into the operational UVIE MCP
pipeline so PDFs are first-class inputs. Video is out of scope. The Phase 16.1 unified
image pipeline is reused, not rewritten.

## Implemented architecture (as built, not as planned)

```
uvie_analyze_pdf(source, question, page_range, max_pages, raster_dpi,
                 max_vlm_pages, vlm_threshold, max_tiles, total_timeout_s)
  ↓
Argument validation                     → INVALID_ARGUMENT
  ↓
resolve_allowed_path()                  → PATH_NOT_ALLOWED (unchanged security)
  ↓
exists / is_file / *.pdf check          → FILE_NOT_FOUND / INVALID_ARGUMENT
  ↓
PdfIngestor.ingest()                    → PDF_PARSE_FAILED on corrupt/encrypted
  (metadata, page_count, per-page text, text spans with bbox/font/size,
   image_count, drawing_count, image_area_ratio, page_type)
  ↓
max_pages bound applied (warnings recorded)
  ↓
PHASE 1 — deterministic preparation (no VLM)
  rasterize scanned/mixed/uncertain pages with PyMuPDF at raster_dpi
  measure Pillow complexity signals (colourfulness, edge density, contrast, ink)
  score = f(image_area_ratio, colourfulness, drawing_count, text_length, edges)
  ↓
PHASE 2 — selective VLM routing
  budget = min(max_vlm_pages or ceil(0.25 × pages), pages − 1)   # never all pages
  select pages with score ≥ vlm_threshold, highest score first, up to budget
  question with no eligible page → rasterize + select the first page only
  ↓
PHASE 3 — per-page perception (sequential, one VLM worker)
  digital            → native text blocks only (no rasterization, no OCR, no VLM)
  scanned            → rasterize → unified pipeline (OCR + geometry) → VLM if selected
  mixed              → rasterize → unified pipeline (OCR skipped) → VLM if selected;
                       native text blocks kept as authoritative, provenance preserved
  uncertain          → treated as scanned
  per-page timeout   → cooperative document deadline; remaining pages marked skipped
  ↓
Document aggregation
  metadata, page_count, selected_pages, processed_pages, page_classifications,
  pages[], overall_status (completed|partial|failed), failed_pages, skipped_pages,
  errors[] (page-tagged), warnings[], vlm_usage{}, resource{}, timing_ms{}, summary
  ↓
Temp cleanup (finally block) + structured MCP output
```

## Component reuse map

| Stage | Reused component | File |
|---|---|---|
| Path security | `resolve_allowed_path` | `src/uvie/security/path_validator.py` |
| PDF metadata/text/spans/classification | `PdfIngestor` | `src/uvie/media/pdf_ingestor.py` |
| Rasterization | PyMuPDF `Page.get_pixmap` | (existing dependency) |
| Geometry / OCR / colours / tiling / fusion / graph | `_run_unified_pipeline` (Phase 16.1) | `src/uvie/adapters/mcp/tools.py` |
| Deterministic layout | `OpenCVLayoutAnalyzer` | `src/uvie/intelligence/cv/` |
| OCR | `TesseractOCRAdapter` via `DocumentAnalysisService` | `src/uvie/intelligence/ocr/` |
| VLM | `OllamaAdapter` + `PolicyTaskRouter` | `src/uvie/adapters/models/` |
| Evidence fusion | `EvidenceFusion` | `src/uvie/application/evidence_fusion.py` |
| Perception schema v2.0 + graph | `PerceptionResult` + `build_perception_graph` | `src/uvie/domain/perception*.py` |
| Config roots | `load_config` / `parse_roots` | `src/uvie/application/config_loader.py` |

## New deterministic components (added, not replaced)

- `_raster_complexity_signals(storage_ref)` — Pillow-only, downscaled to ≤256 px;
  returns colourfulness, edge density, contrast, ink ratio.
- `_vlm_complexity_score(signals, image_area_ratio, drawing_count, text_length)` —
  weighted 0..1 score (0.30 image area, 0.30 colour, 0.15 vectors, 0.15 sparse text,
  0.10 edges).
- `_vlm_page_budget(page_count, requested)` — enforces "never every page".
- `_select_vlm_pages(scores, budget, question, threshold)` — ranked selection with a
  per-page reason string.
- `PdfIngestor._image_area_ratio(page)` — embedded image coverage per page.

## Backward compatibility

- `uvie_analyze_image` keeps its legacy `AnalysisResult` fields and gains the additive
  `perception` block; it still runs VLM by default (`vlm_policy="always"`), so existing
  callers see no behaviour change.
- `_run_unified_pipeline` gained optional parameters (`run_ocr`, `vlm_policy`,
  `max_tiles`, `vlm_reason`) that default to the previous behaviour.
- No tool removed or renamed; tool count 10 → 11.
- `UVIE_ALLOWED_INPUT_ROOTS` and `UVIE_SECURITY__ALLOWED_INPUT_ROOTS` both work.
