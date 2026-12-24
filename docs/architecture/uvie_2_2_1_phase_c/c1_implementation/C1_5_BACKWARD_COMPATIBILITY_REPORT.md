# C1.5 — Backward Compatibility Report

Claim: C1.5 is **additive and non-mandatory** everywhere. Every pre-existing UVIE 2.2.1 contract
that C1.1–C1.4 established is preserved, and the full pre-existing suite still passes unchanged.
Evidence: `pytest -q` → 806 passed (770 baseline + 36 new), with no modifications to existing
test files.

## 1. Contract-by-contract verification

| Contract | Status | Evidence |
|----------|--------|----------|
| MCP tool names and input schemas | Unchanged (11 tools) | `test_tool_names_and_input_schemas_unchanged`, `test_analyze_pdf_tool_schema_present` |
| MCP v1 response schema (`_result_to_dict`) | Unchanged | `test_mcp_legacy_result_schema_has_no_new_keys` (C1.4), PDF tests |
| MCP `uvie_analyze_pdf` response keys | Unchanged; only additive document/page evidence and provenance keys | `test_mcp_analyze_pdf.py` (103 passed) |
| REST routes and response schemas | Same 8 routes; no PDF route added | `test_rest_routes_unchanged_and_pdf_service_shared_with_mcp_registry` |
| REST response key sets | Unchanged | `test_c1_2_rest_orchestrator_wiring.py` |
| Document analysis behavior | Unchanged; service reused in PDF pipeline | `test_document_analysis_is_reused_not_duplicated` |
| Evidence and Finding contracts | Unchanged; only additive evidence records | Phase B and C1.4 tests pass |
| UUID identity and `str_id` | Preserved; new identities are derived UUIDs, not arbitrary | `test_pdf_and_page_identity_are_stable_across_repeated_runs` |
| Provenance contracts | Unchanged; PDF uses existing `Provenance` | `test_provenance_*` in C1.5 suite |
| VIRL behavior | Unchanged | C1.3 transport tests pass |
| `reason()` semantics | Unchanged | `test_visual_reasoning_service.py` passes |
| `reason_perception()` semantics | Unchanged; no provenance keys in payload | `test_reason_perception_payload_shape_and_domain_provenance` |
| Validation and fusion behavior | Unchanged; PDF evidence is not fused | `test_b5`, `test_b6`, `test_phase_b_error_evidence_excluded_from_fusion` |
| Memory safety restrictions | Preserved; resource gate unchanged | `test_deadline_reliability.py`, `test_concurrency_safety.py` |
| Custom `ResultNormalizer` contract | Preserved | `test_image_service_custom_normalizer_contract_unchanged` |
| Service call signatures | Only additive keyword-only parameters | All service tests pass unmodified |

## 2. Compatibility decisions

1. **REST does not get a PDF route.** ADR-07 excludes compare/audit/tile/PDF REST endpoints unless
   demonstrated need; C1.5 therefore introduces no `/v1/analyze/pdf`.
2. **MCP keeps the legacy fallback.** `ToolRegistry` creates a `PDFAnalysisService` bound to
   `_run_unified_pipeline` only when no injected service is supplied, preserving all existing tests
   that instantiate registries without an orchestrator.
3. **PDF response remains a service dictionary.** The MCP tool wraps it in `{status, result}` exactly
   as before; no new top-level key is introduced.
4. **CoordinateSpace gains `PDF_POINTS`.** This is an additive enum value used to represent native
   PDF coordinates honestly; existing values and conversions are unchanged.
5. **`PdfIngestor.ingest()` remains backward compatible.** The new `max_pages` argument is keyword-only
   and optional; existing callers receive the same page list when it is omitted.

## 3. Git state

- No commit, push, merge, reset, clean or deletion of untracked files was performed.
- HEAD remains `77f57cd7ad4359adb3761015608520e566f14b51`.
- All Phase A, Phase B and C1.1–C1.4 work remains preserved.
