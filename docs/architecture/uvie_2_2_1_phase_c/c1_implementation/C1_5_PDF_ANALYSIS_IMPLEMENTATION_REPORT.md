# C1.5 — PDF Analysis Service Extraction, Orchestration and Integration: Implementation Report

- Phase: UVIE 2.2.1, Phase C1.5 only (C1.6 not started)
- Date: 2026-12-24
- Branch: `feature/p15-security-release`; HEAD at start `77f57cd7ad4359adb3761015608520e566f14b51`
- Baseline: C1.4 complete (770 passed, 3 warnings; ruff 0; mypy 0; 152 formatted)
- Status: **PASS WITH LIMITATIONS**
- Commit/push/merge: none.

## 1. Decision

Extract the full PDF processing pipeline from `adapters/mcp/tools.py::_handle_analyze_pdf` into a dedicated
application service `PDFAnalysisService`, preserving the existing three-phase flow and output contract,
while adding C1.4-style evidence identities, lineage and provenance. The service owns PDF validation,
resource limits, temporary resources, page evidence and provenance. It never imports MCP classes; page
perception is injected from `VisualReasoningOrchestrator.reason_perception()`.

## 2. Pre-change PDF architecture audit

Before editing, the PDF logic lived entirely in the MCP transport (`_handle_analyze_pdf`, ~470 lines):

- `resolve_allowed_path()` + file/extension validation.
- `PdfIngestor.ingest()` for native metadata/text/classification.
- PyMuPDF rasterization into `tempfile.gettempdir()/uvie_pdf_pages/<uuid>/page_N.png`.
- Selective VLM routing (`_vlm_page_budget`, `_vlm_complexity_score`, `_select_vlm_pages`) and a question fallback.
- RAM precheck (`check_ram_available`, 1000 MB gate) before phase 3.
- Sequential per-page perception via `self._run_unified_pipeline()`.
- Document-level aggregation, deadline/cancellation reporting, temp cleanup only in the phase-3 `finally`.

Additional findings:

- `ToolRegistry` did not hold a PDF service; default wiring did not register one.
- `PdfIngestor.ingest()` extracted every selected page even when `max_pages` would truncate later; it aborted the whole document on a single page extraction error.
- Temp cleanup occurred only around phase 3; preparation and RAM-gate failures leaked temp files.
- Temp paths used a UUID directory with predictable `page_N.png` names.
- Encrypted/password-protected PDFs completed as empty pages rather than failing as `PDF_PARSE_FAILED`.
- Page-level evidence identities did not exist; native text spans carried only string `block_id`s.
- No provenance was captured for PDF outputs.

## 3. New PDFAnalysisService (`src/uvie/application/pdf_analysis_service.py`)

Responsibilities and implementation:

- `PdfAnalysisOptions` frozen dataclass with validation for all existing arguments.
- `analyze(source, *, question, page_range, max_pages, raster_dpi, max_vlm_pages, vlm_threshold, max_tiles, total_timeout_s, tile_inference)` returns the established document result (without `{status, result}` wrapping).
- `_validate_source`: existence, `.pdf` suffix, size limit.
- `_new_context`: stable or per-run identity root, source `Evidence`, source hash, warnings.
- `_prepare_pages`: sequential ingestion and rasterization; per-page failures preserved.
- `_route_vlm`: selective routing and question fallback.
- `_check_ram`: existing 1000 MB gate.
- `_process_pages`: sequential page processing, evidence attachment, temp cleanup after every page, timeout handling.
- `_attach_lineage`: page/source/native/raster/OCR evidence records, page provenance, evidence validation.
- `_aggregate`: document-level evidence, provenance, validation, resource and timing results.
- `_page_provenance` / `_document_provenance`: real Phase B provenance.
- `_PdfTempWorkspace`: random UUID workspace, `mkstemp`-based safe page files, idempotent cleanup on success/exception/cancellation.

No function exceeds 100 lines (verified by AST: maximum is `_aggregate` at 76 lines).

## 4. PDF extraction and page processing

- Native `PdfIngestor` is extended, not replaced:
  - optional `max_pages` bound in `ingest()` (selected-page list is still complete),
  - per-page extraction failure isolation in `_ingest_page` / `_failed_page`,
  - encrypted/password-protected documents raise a parse error before extraction.
- Page rasterization moved into `PdfIngestor.render_page()` (media layer), so the application
  service no longer imports `pymupdf` and vendor-specific code stays out of application logic.
- Page raster pixel count is checked against `security.max_pixels` before allocation.
- Each page is processed sequentially; raster buffers are released immediately after `pix.save`.
- `page_limit_applied` and `evidence_identity` are additive result fields.

## 5. Evidence lineage and provenance

- Source PDF `Evidence` (`kind="pdf_source"`) uses a UUID identity derived from the real source
  hash when available, otherwise an explicit per-run root; `asset_ref` and `str_id` are stable.
- Page evidence (`kind="pdf_page"`) parents the source evidence.
- Native text evidence (`kind="pdf_text"`), raster evidence (`kind="page_image"`) and OCR evidence
  (`kind="ocr_text"`) each carry real parent references, coordinates and text excerpts.
- No self-reference, no duplicate parent references, no fabricated model IDs/digests.
- Page and document `Provenance` use `engine="pymupdf"`, `adapter="PdfIngestor"`,
  `coordinate_space=PDF_POINTS`, real source hash, measured duration and actual transformation history.
- OCR lineage uses the raster evidence as parent when OCR ran.
- Page and document `evidence_validation` uses the existing `EvidenceValidator`.

## 6. Orchestrator integration

- `DefaultDependencies` gains `pdf_service: PDFAnalysisService`, constructed once after the orchestrator.
- `PDFAnalysisService` is bound to `orchestrator.reason_perception`, avoiding multiple service instances.
- Resource limits use existing configuration (`max_file_size_mb`, `max_pixels`).
- `reason()` and `reason_perception()` semantics are unchanged.
- No REST PDF endpoint was added; no new persistence layer or cloud dependency.

## 7. MCP integration

- `ToolRegistry` gains an optional `pdf_service`; if absent, it creates one bound to
  `_run_unified_pipeline`, preserving the legacy fallback.
- `_handle_analyze_pdf` is now a thin transport adapter: resolve path, call service, wrap result.
- Existing tool names, input schema, output keys, value types, error behavior and path security
  remain unchanged. The MCP tool still owns transport-level validation and error mapping.
- No second full PDF implementation remains in `tools.py`; only the selective VLM helpers are
  imported from the service for backward-compatible test access.

## 8. REST compatibility

- No new REST route or schema. OpenAPI paths remain exactly the original eight.
- `create_app` gains an optional `pdf_service` and exposes it as `app.state.pdf_service`, shared
  with the in-process `ToolRegistry`.
- `create_default_app` injects the canonical instance from `build_default_dependencies`.

## 9. Memory and resource management

- Sequential page processing by default; bounded page rendering via `max_raster_pixels`.
- Page raster buffers are released immediately after saving.
- Temporary files use `mkstemp` in a random workspace; cleanup runs after every page and on
  exceptions/cancellation.
- RAM precheck remains at 1000 MB before heavy VLM work.
- File size, page count and raster pixel limits are enforced.
- Resource and temporary-file results are reported honestly (created/cleaned counts).

## 10. Temporary-file lifecycle

- `_PdfTempWorkspace` creates the workspace with `tempfile.mkdtemp` and per-page files with
  `tempfile.mkstemp`.
- Cleanup occurs after each page and in `__exit__`, including for invalid input, resource-limit
  failure, preparation failure, perception exceptions, `KeyboardInterrupt` and workspace creation failure.
- No user file is overwritten; no temp file leaks into the source directory.
- Crash-safe startup cleanup is not claimed; the gap is documented.

## 11. Error and partial-result behavior

- Invalid/corrupt/encrypted/missing/disallowed inputs and oversized files are classified with existing
  error codes and safe messages.
- Page rendering/perception failures are recorded per page; valid pages remain `completed`.
- Empty PDFs are reported explicitly with `page_count=0` and no fabricated success.
- Page truncation is `partial`, never `completed`.
- Deadline overrun attribution is unchanged.

## 12. Files changed in C1.5

New:

- `src/uvie/application/pdf_analysis_service.py`
- `tests/unit/test_c1_5_pdf_analysis_service.py` (35 tests)
- `tests/integration/test_c1_5_pdf_orchestration.py` (12 tests)

Modified:

- `src/uvie/media/pdf_ingestor.py`
- `src/uvie/adapters/mcp/tools.py`
- `src/uvie/adapters/mcp/server.py`
- `src/uvie/api/app.py`
- `src/uvie/application/default_dependencies.py`
- `src/uvie/domain/enums.py` (`CoordinateSpace.PDF_POINTS`)

No deletions, no commits, no resets, no new dependencies.

## 13. Validation summary

`python -m pytest -q` → **806 passed, 3 warnings**.
`ruff check src tests` → clean.
`ruff format --check src tests` → 155 files already formatted.
`mypy src` → no issues in 78 source files.
Focused C1.5/PDF/document/provenance/MCP/REST/C1.1–C1.4/Phase A/B1–B6 suite → **509 passed**.
No function in `pdf_analysis_service.py` or `pdf_ingestor.py` exceeds 100 lines.

## 14. Remaining C1.6 work

- End-to-end perception and PDF regression tests, MCP/REST parity verification and typed fusion
  migration remain for C1.6.
- PDF-specific provenance tests are included in C1.5; C1.6 should run them in the final regression.

See `C1_5_REMAINING_LIMITATIONS.md`.
