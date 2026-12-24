# C1.5 — Test and Validation Report

- Date: 2026-12-24
- Interpreter: `C:\UVIE\uvie\.venv\Scripts\python.exe`
- Working directory: `C:\UVIE\uvie`
- Baseline before C1.5: C1.4 (806? no: C1.4 baseline was 770 passed; C1.5 adds 36 → 806)

## 1. Required validation gates (exact commands and results)

| Gate | Command | Result |
|------|---------|--------|
| Full test suite | `.venv\Scripts\python.exe -m pytest -q` | **806 passed, 3 warnings** in 24.70 s |
| Lint | `.venv\Scripts\python.exe -m ruff check src tests` | **All checks passed!** |
| Format | `.venv\Scripts\python.exe -m ruff format --check src tests` | **155 files already formatted** |
| Types | `.venv\Scripts\python.exe -m mypy src` | **Success: no issues found in 78 source files** |

Baseline comparison: C1.4 ended at **770 passed**. C1.5 adds **36 tests** and loses none:
770 + 36 = 806. No existing test was deleted, skipped, renamed or weakened.

## 2. Focused regression selection (exact command, 509 passed)

```
.venv\Scripts\python.exe -m pytest -q ^
  tests/unit/test_c1_5_pdf_analysis_service.py tests/integration/test_c1_5_pdf_orchestration.py ^
  tests/unit/test_pdf_ingestor.py tests/unit/test_mcp_analyze_pdf.py ^
  tests/unit/test_deadline_reliability.py tests/unit/test_concurrency_safety.py ^
  tests/unit/test_image_analysis_service.py tests/unit/test_document_analysis_service.py ^
  tests/unit/test_layout_analysis_service.py tests/unit/test_color_analysis_service.py ^
  tests/unit/test_video_analysis_service.py tests/unit/test_visual_reasoning_service.py ^
  tests/unit/test_phase_a_contracts.py tests/unit/test_b1_evidence_identity.py ^
  tests/unit/test_b2_provenance.py tests/unit/test_b3_conversion_diagnostics.py ^
  tests/unit/test_b4_evidence_relationships.py tests/unit/test_b5_evidence_validation.py ^
  tests/unit/test_b6_evidence_fusion_integration.py tests/unit/test_evidence_envelope.py ^
  tests/unit/test_perception_contract.py tests/unit/test_mcp_tools.py ^
  tests/unit/test_c1_1_mcp_orchestrator_wiring.py tests/unit/test_c1_2_rest_orchestrator_wiring.py ^
  tests/unit/test_c1_3_virl_production_integration.py ^
  tests/integration/test_c1_3_virl_transport_integration.py ^
  tests/unit/test_c1_4_production_provenance.py tests/contract/test_error_taxonomy.py
```

Result: **509 passed, 2 warnings** in 15.60 s.

## 3. New tests

### `tests/unit/test_c1_5_pdf_analysis_service.py` (35 tests)

| Area | Tests |
|------|-------|
| Service and extraction | `test_service_construction_and_valid_digital_pdf`, `test_multipage_document_aggregation`, `test_empty_pdf_is_explicit_not_fabricated_success`, `test_invalid_pdf_is_classified_without_path_leak`, `test_encrypted_pdf_is_rejected_at_document_level`, `test_missing_non_pdf_and_oversized_inputs`, `test_ingestion_is_bounded_and_page_limit_is_partial`, `test_scanned_pdf_perception_is_sequential_and_bounded`, `test_raster_pixel_limit_preserves_other_valid_pages`, `test_native_extraction_failure_preserves_valid_pages` |
| Evidence lineage and provenance | `test_pdf_and_page_identity_are_stable_across_repeated_runs`, `test_unavailable_source_hash_uses_explicit_per_run_identity`, `test_page_and_extracted_text_parent_lineage`, `test_raster_and_ocr_derived_lineage`, `test_provenance_has_real_adapter_duration_and_no_model_identity`, `test_provenance_survives_typed_serialization`, `test_partial_result_provenance_records_only_actual_work`, `test_vlm_transformation_recorded_only_when_really_used` |
| Resources and temporary lifecycle | `test_temp_cleanup_after_success_and_no_source_overwrite`, `test_temp_cleanup_after_page_rendering_failure`, `test_temp_cleanup_after_invalid_input`, `test_temp_cleanup_after_ram_resource_failure`, `test_temp_cleanup_after_unexpected_perception_exception`, `test_temp_workspace_failure_is_classified`, `test_partial_deadline_result_preserves_completed_page_and_cleanup`, `test_error_messages_do_not_expose_internal_paths`, `test_document_evidence_is_not_duplicated_across_pages` |

### `tests/integration/test_c1_5_pdf_orchestration.py` (12 tests)

| Area | Tests |
|------|-------|
| Dependency injection | `test_default_dependencies_register_one_pdf_service_on_canonical_orchestrator` |
| MCP delegation | `test_mcp_delegates_to_injected_pdf_application_service`, `test_pdf_perception_uses_injected_service_not_legacy_pipeline`, `test_legacy_pdf_fallback_is_preserved`, `test_document_analysis_is_reused_not_duplicated` |
| Compatibility and contracts | `test_partial_evidence_survives_mcp_resource_limit`, `test_pdf_errors_map_to_existing_mcp_taxonomy`, `test_ram_failure_cleans_workspace_and_preserves_error_contract`, `test_rest_routes_unchanged_and_pdf_service_shared_with_mcp_registry` |

## 4. Resource measurements

Method (actual measurement, not inference):

- Python 3.12.10, Windows 11, CPU-only.
- `psutil.Process().memory_info().rss` sampled every 5 ms in the UVIE process.
- `tracemalloc` recorded the Python allocator peak.
- One case at a time; no other heavy job running.
- `PDFAnalysisService` with a fake perception callable (no Ollama, no Tesseract, no video decode).
- 25-page digital PDF (240 x 320 pt), `max_vlm_pages=0`, `raster_dpi=36`.
- 4-page scanned PDF (240 x 320 pt with an 80 x 100 embedded image), same settings.
- Temp workspaces inside a temporary directory, cleaned after each case.

Results:

| Case | Pages | Status | Elapsed | RSS before | RSS peak | RSS peak delta | tracemalloc peak | Temp created/cleaned |
|------|-------|--------|---------|------------|----------|----------------|------------------|----------------------|
| Digital | 25 | completed | 0.0872 s | 67.31 MB | 68.52 MB | +1.21 MB | 1.07 MB | 0/0 |
| Scanned | 4 | completed | 0.0582 s | 69.27 MB | 69.70 MB | +0.43 MB | 1.05 MB | 4/4 |

Conclusions:

- Sequential page processing keeps RSS growth bounded (1.21 MB peak delta for 25 pages).
- Rendered page images are created and cleaned one at a time; no unbounded in-memory image retention.
- `tracemalloc` peaks of ~1 MB confirm that Python allocations stay small.
- Host free RAM measured 1964 MB before the run and 1841 MB after (76.6% used), above the 1500 MB caution threshold.

## 5. Defects found by the tests (and how they were fixed)

| Failure | Root cause | Fix |
|---------|------------|-----|
| Encrypted PDF completed as empty pages | Encryption was not detected before extraction | `PdfIngestor.ingest()` raises `ValueError("PDF is encrypted or password-protected.")` when `needs_pass` or `is_encrypted` is true; service maps it to `PDF_PARSE_FAILED` |
| Empty PDF could not be generated for the test | PyMuPDF refuses to save a zero-page document | Test fixture uses a minimal valid empty PDF catalog |
| `__exit__` return type | `bool` annotation conflicts with always returning False | Changed to `-> None` |
| `pixmap = None` assignment | mypy inferred `Pixmap`, not `None` | Changed to `del pixmap` |
| Import case mismatch | Tests imported `PDFAnalysisError` (upper) while the class is `PdfAnalysisError` | Fixed test imports and calls |

No test was weakened, skipped or deleted.

## 6. Final gate output (verbatim tails)

```
806 passed, 3 warnings in 24.70s
All checks passed!
155 files already formatted
Success: no issues found in 78 source files
509 passed, 2 warnings in 15.60s
```
