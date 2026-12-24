# C1.4 — Test and Validation Report

- Date: 2026-12-24
- Interpreter: `C:\UVIE\uvie\.venv\Scripts\python.exe` (system Python314 has no ruff; the project venv is authoritative)
- Working directory: `C:\UVIE\uvie`
- Branch: `feature/p15-security-release`; no commits created.

## 1. Required validation gates (exact commands and results)

| Gate | Command | Result |
|------|---------|--------|
| Full test suite | `.venv\Scripts\python.exe -m pytest -q` | **770 passed, 3 warnings** in 24.30 s |
| Lint | `.venv\Scripts\python.exe -m ruff check src tests` | **All checks passed!** |
| Format | `.venv\Scripts\python.exe -m ruff format --check src tests` | **152 files already formatted** |
| Types | `.venv\Scripts\python.exe -m mypy src` | **Success: no issues found in 77 source files** |

The 3 warnings are pre-existing and unrelated to C1.4: Starlette `TestClient` deprecation, `fitz`
API deprecation, and the intentional PIL `DecompressionBombWarning` in
`tests/unit/test_media_validation.py::test_validate_pixel_limit_rejected`.

Baseline comparison: C1.3 ended at **735 passed**. C1.4 adds **35 tests** and loses none:
735 + 35 = 770. No test was deleted, skipped, renamed or weakened.

## 2. Focused regression selection (exact command, 455 passed)

```
.venv\Scripts\python.exe -m pytest -q ^
  tests/unit/test_c1_4_production_provenance.py ^
  tests/unit/test_image_analysis_service.py tests/unit/test_document_analysis_service.py ^
  tests/unit/test_layout_analysis_service.py tests/unit/test_color_analysis_service.py ^
  tests/unit/test_video_analysis_service.py tests/unit/test_visual_reasoning_service.py ^
  tests/unit/test_phase_a_contracts.py tests/unit/test_b1_evidence_identity.py ^
  tests/unit/test_b2_provenance.py tests/unit/test_b3_conversion_diagnostics.py ^
  tests/unit/test_b4_evidence_relationships.py tests/unit/test_b5_evidence_validation.py ^
  tests/unit/test_b6_evidence_fusion_integration.py tests/unit/test_evidence_envelope.py ^
  tests/unit/test_perception_contract.py tests/unit/test_mcp_tools.py ^
  tests/unit/test_mcp_analyze_pdf.py tests/unit/test_c1_1_mcp_orchestrator_wiring.py ^
  tests/unit/test_c1_2_rest_orchestrator_wiring.py tests/unit/test_c1_3_virl_production_integration.py ^
  tests/integration/test_c1_3_virl_transport_integration.py tests/contract/test_error_taxonomy.py
```

Result: **455 passed, 1 warning** in 11.62 s — covers C1.4, all five services, provenance
conversion, MCP, REST, C1.1–C1.3, Phase A and Phase B1–B6.

## 3. New tests in `tests/unit/test_c1_4_production_provenance.py` (35)

| Area | Tests |
|------|-------|
| Provenance construction / no fabrication | `test_build_provenance_never_fabricates_identity` |
| Domain ↔ record conversion (12 fields) | `test_provenance_record_round_trip_preserves_all_twelve_fields` |
| Real bounded source hashing | `test_asset_source_hash_is_real_and_bounded` |
| Parent normalisation (dedup/order/self-ref) | `test_normalize_parent_ids_dedupes_orders_and_drops_self` |
| UUID + `str_id` preservation across conversions | `test_propagate_parent_ids_preserves_uuid_identity_across_conversions` |
| Envelope typed/untyped equality | `test_envelope_carries_matching_typed_and_untyped_provenance` |
| Reliability fields excluded from provenance | `test_diagnostics_mapping_excludes_reliability_categories` |
| Legacy payload projection | `test_without_provenance_only_strips_transport_projection` |
| Image service provenance | `test_image_service_populates_real_provenance` |
| Image parent lineage | `test_image_service_preserves_supplied_parent_lineage` |
| VIRL diagnostics, exactly one provider call | `test_image_service_virl_diagnostics_without_duplicate_inference` |
| Adapter failure → no success provenance | `test_image_service_failure_produces_no_provenance_result` |
| Custom normalizer contract preserved | `test_image_service_custom_normalizer_contract_unchanged` |
| Cache-hit transformation | `test_image_service_cache_hit_records_real_cache_transformation` |
| Document provenance + lineage | `test_document_service_provenance_and_lineage` |
| Document real coordinate transform | `test_document_service_records_real_coordinate_transform` |
| Document invalid input | `test_document_service_invalid_input_raises_without_provenance` |
| Layout provenance | `test_layout_service_provenance_and_source_evidence` |
| Colour provenance (actual palette size) | `test_color_service_provenance_records_actual_palette_size` |
| Multi-parent lineage in three services | `test_services_accept_real_multi_parent_lineage` |
| Video → frame / temporal lineage | `test_video_service_frame_lineage_and_timestamps` |
| Video caller-supplied parents | `test_video_service_reuses_caller_parents_without_new_source` |
| Video empty frame result | `test_video_service_empty_frame_result_keeps_honest_provenance` |
| Orchestrator aggregation + envelope | `test_reason_aggregates_component_provenance_and_envelope` |
| Partial failure (`not_captured`, evidence kept) | `test_reason_partial_failure_marks_not_captured_and_keeps_evidence` |
| Video component + video failure `not_captured` | `test_reason_video_component_and_failure_not_captured` |
| v2.0 payload shape + domain provenance | `test_reason_perception_payload_shape_and_domain_provenance` |
| VLM failure keeps deterministic evidence | `test_reason_perception_vlm_failure_keeps_deterministic_evidence` |
| MCP ≡ REST provenance (document, colours) | `test_mcp_and_rest_expose_equivalent_provenance` (2 parametrized cases) |
| REST layout + visual question provenance | `test_rest_layout_and_visual_question_expose_provenance` |
| Legacy MCP v1 schema frozen | `test_mcp_legacy_result_schema_has_no_new_keys` |
| MCP + REST video lineage | `test_mcp_and_rest_video_frame_lineage` |
| Summary aggregation | `test_provenance_summary_aggregates_only_real_components` |
| Evidence serialisation identity/self-parent | `test_evidence_to_dict_preserves_identity_and_drops_self_parent` |

All tests use fakes/in-memory fixtures: no Ollama instance, no Tesseract invocation, no video
decoding, no new dependency, no additional model instance.

## 4. Resource measurements

| Time (2026-12-24) | Free RAM | Total | CPU | Verdict |
|-------------------|----------|-------|-----|---------|
| 21:30:13 (before edits) | 1833 MB | 7884 MB | 17% | OK for ONE heavy job at a time |
| 21:47:40 (after gates) | 1784 MB | 7884 MB | 37% | OK for ONE heavy job at a time |

- One heavy job at a time was maintained (test runs and lint/type gates were sequential).
- **No memory-pressure failure occurred during C1.4.** The C1.3-era host pressure class
  (`KeyError: 'result'`, `assert 'completed' == 'error'` in PDF tests at ~768–1055 MB free,
  and the earlier `RAM_INSUFFICIENT ... only 953 MB free` gate) did **not** recur; no source
  workaround was needed and no memory safety control was weakened.
- Provenance adds no heavyweight dependency, no model instance, no duplicate inference and no
  database. Hashing is streamed in 1 MiB chunks; service-side hashing is capped at 64 MiB.

## 5. Defects found by the tests during C1.4 (and how they were fixed)

| Failure (first observed) | Root cause | Fix |
|--------------------------|------------|-----|
| `test_analyze_routes_and_normalizes` — `TypeError: replace() should be called on dataclass instances` | A custom `ResultNormalizer` may return a non-dataclass object. | `_attach_provenance()` attaches only to genuine `AnalysisResult` instances; other normalizer outputs pass through untouched. |
| 3 MCP legacy-vs-orchestrator parity failures + REST/MCP perceive parity failure | Provenance/envelope keys and volatile envelope timestamps inside the v2.0 payload break the C1.1 cross-run parity contract; the legacy fallback also builds its own `OpenCVLayoutAnalyzer`, so it cannot mirror service provenance. | v2.0 payload left unchanged (D6); provenance moved to service results, domain results and `reason()`; measurement channels projected with `without_provenance()` in both pipelines. Tests were **not** modified. |
| 3 initial C1.4 test failures | Fake OCR's own provenance was not synced with its top-level preprocessing; aggregate parent list did not include the run source; MCP video rebuilt its result without the service lineage. | Fake mirrors the real adapter; pipeline block now exposes the same parent set as the envelope; MCP video additively inherits service provenance/lineage (D8). |

| Missing video entry in `not_captured` (found in the final self-review of `reason()`) | The video capability aggregated provenance but its exception branch did not record the failure, unlike colour/OCR/layout/VLM. | Added `provenance_missing.append("video")` and the covering test `test_reason_video_component_and_failure_not_captured`; re-ran all gates. |

## 6. Final gate output (verbatim tails)

```
770 passed, 3 warnings in 24.30s
All checks passed!
152 files already formatted
Success: no issues found in 77 source files
455 passed, 1 warning in 11.62s
```
