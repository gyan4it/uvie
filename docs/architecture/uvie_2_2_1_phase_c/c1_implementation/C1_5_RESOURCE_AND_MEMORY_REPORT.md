# C1.5 — Resource and Memory Report

## 1. Environment

- Windows 11, Intel i3-1115G4, 8 GB RAM, CPU-only.
- Python 3.12.10, no paid APIs, no cloud services, no additional model instance.
- Resource checks use the existing `resource_gate.py` implementation.

## 2. Resource controls implemented or preserved

| Control | Location | Behavior |
|---------|----------|----------|
| File size | `PDFAnalysisService._validate_source` | rejects files above `security.max_file_size_mb` (default 500 MB) |
| Page count | `PdfIngestor.ingest(max_pages=...)` | only extracts requested/bounded pages; selected page count still reported |
| Raster pixels | `PdfIngestor.render_page` | rejects page raster above `security.max_pixels` (default 40,000,000) |
| RAM | `PDFAnalysisService._check_ram` | existing 1000 MB gate before heavy VLM work |
| DPI | `PdfAnalysisOptions.validate` | raster DPI must be 36–600 |
| Tiles | `PdfAnalysisOptions.validate` | max_tiles must be >= 1 |
| Sequential processing | `_process_pages` | one page at a time; `_call_lock` serializes MCP dispatch |
| Bounded buffers | `_prepare_page` | native spans and raster signals only for one page at a time |
| Prompt image size | `TilingEngine` and raster DPI | bounded by existing max dimension and max_tiles |
| Temp cleanup | `_PdfTempWorkspace` | after every page, on exceptions, on cancellation, on invalid input |

## 3. Temporary-file lifecycle

- Workspace created with `tempfile.mkdtemp(prefix="uvie_pdf_pages_")`.
- Page files created with `tempfile.mkstemp(prefix="page_N_", suffix=".png")`.
- No predictable filenames inside a predictable directory.
- Cleanup runs after each page, including failed and skipped pages.
- Cleanup runs on invalid input before workspace creation.
- Cleanup runs on RAM-gate failure, resource-limit failure, perception exceptions and `KeyboardInterrupt`.
- No source file is modified or overwritten.
- Temp files never leak into the source directory.

## 4. Measured memory usage (actual measurement)

Method:

- Python 3.12.10, Windows 11, CPU-only, 8 GB RAM.
- `psutil.Process().memory_info().rss` sampled every 5 ms in the UVIE process.
- `tracemalloc` recorded the Python allocator peak.
- One case at a time; no other heavy job running.
- `PDFAnalysisService` with a fake perception callable (no Ollama, no Tesseract, no video decode).
- Digital case: 25 pages, 240 x 320 pt, `max_vlm_pages=0`, `raster_dpi=36`.
- Scanned case: 4 pages, 240 x 320 pt with an 80 x 100 embedded image, same settings.
- Temp workspaces inside a temporary directory, cleaned after each case.

Results:

| Case | Pages | Status | Elapsed | RSS before | RSS peak | RSS peak delta | tracemalloc peak | Temp created/cleaned |
|------|-------|--------|---------|------------|----------|----------------|------------------|----------------------|
| Digital | 25 | completed | 0.0872 s | 67.31 MB | 68.52 MB | +1.21 MB | 1.07 MB | 0/0 |
| Scanned | 4 | completed | 0.0582 s | 69.27 MB | 69.70 MB | +0.43 MB | 1.05 MB | 4/4 |

Conclusions:

- Sequential page processing keeps RSS growth bounded (1.21 MB peak delta for 25 pages).
- Rendered page images are created and cleaned one at a time; no unbounded in-memory image retention.
- `tracemalloc` peaks of approximately 1 MB confirm that Python allocations stay small.
- Host free RAM measured 1964 MB before the run and 1841 MB after (76.6% used), above the 1500 MB caution threshold.

## 5. Resource failure behavior

- `RAM_INSUFFICIENT`: service raises `PdfAnalysisError` with code `RAM_INSUFFICIENT`, retryable true,
  and cleans all temporary files.
- `MEDIA_LIMIT_EXCEEDED`: oversized PDF or page raster returns a page-level or document-level error
  without allocating the oversized raster.
- Per-page raster failure: failed page is recorded with `status="failed"`; valid pages remain completed.
- No pages are silently skipped to avoid memory errors.
- Incomplete PDFs are reported as `partial` or `failed`, never `completed`.

## 6. Remaining crash-recovery gap

The implementation handles normal exceptions, invalid input, resource-limit failure and cancellation
through context managers. It does not recover temporary files after a process crash, power loss or
`os._exit`. A startup cleanup mechanism would require a broader reliability architecture change and
is not authorized in C1.5. The gap is documented rather than claimed as solved.
