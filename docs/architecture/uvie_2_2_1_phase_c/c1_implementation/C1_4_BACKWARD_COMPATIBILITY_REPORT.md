# C1.4 — Backward Compatibility Report

Claim: C1.4 is **additive and non-mandatory** everywhere. Every pre-existing UVIE 2.2.1 contract
that C1.1–C1.3 established is preserved, and the full pre-existing suite (735 tests) still passes
unchanged. Evidence: `pytest -q` → 770 passed (735 + 35 new), with zero modifications to existing
test files.

## 1. Contract-by-contract verification

| Contract | Status | Evidence |
|----------|--------|----------|
| Domain contracts (`Provenance`, `Evidence`, `Finding`, `ConversionResult`, `ProvenanceRecord`, `EvidenceEnvelope`) | **Unchanged.** No field removed, renamed or retyped; no new required field. | `test_phase_a_contracts.py`, `test_b1…b6`, `test_evidence_envelope.py` all pass |
| `AnalysisResult` | One optional field `provenance` (default `None`) appended; constructor calls with existing arguments are unaffected. | `test_domain_models.py`, `test_perception_contract.py` pass |
| UUID identity / `str_id` | Preserved; lineage updates use `dataclasses.replace` on frozen dataclasses. | `test_b1_evidence_identity.py`, new lineage tests |
| `Evidence`/`Finding` interfaces | Unchanged; only consumed by the new helper. | Phase B tests pass |
| MCP tool names and input schemas | Unchanged (11 tools, same names/schemas). | `test_tool_names_and_input_schemas_unchanged` |
| MCP v1 response schema (`_result_to_dict`) | **Byte-identical**: no `provenance` key added. | `test_mcp_legacy_result_schema_has_no_new_keys`, `test_c1_1` suite |
| REST routes and response schemas | Same 8 routes; `_result_to_dict` unchanged; strict key-set assertion in `test_c1_2` (line 499) still passes. Service-dict responses only gain additive keys. | `test_c1_2_rest_orchestrator_wiring.py` |
| `reason()` | Same keys plus additive `provenance` and `evidence_envelope`. | `test_visual_reasoning_service.py`, `test_c1_2` visual-question tests |
| `reason_perception()` (v2.0 payload) | **Shape unchanged** — no `provenance`/`evidence_envelope` keys, no claim parent keys, measurement values projected without provenance. | `test_reason_perception_payload_shape_and_domain_provenance`; 4 parity tests pass |
| MCP legacy fallback pipeline | Same output as before C1.4 (its measurement channels use the same projection). | `test_orchestrator_backed_output_matches_legacy_parity[uvie_analyze_image/uvie_perceive]`, `test_tiled_analyze_image_parity` |
| REST ≡ MCP perception parity | Preserved. | `test_rest_perceive_parity_with_mcp_uvie_perceive` |
| VIRL reliability behaviour (C1.3) | Unchanged: same retry allowlist, backoff, deadline, cancellation semantics, error mapping, response validation. C1.4 only subscribes to the existing `on_diagnostics` hook in the default wiring. | `test_c1_3_virl_production_integration.py` (27), `test_c1_3_virl_transport_integration.py` (8) |
| Phase B validation / fusion | Unchanged: ERROR-level evidence excluded, WARNING-level retained, no typed-fusion migration. | `test_b5`, `test_b6`, `test_phase_b_error_evidence_excluded_from_fusion` |
| Partial-result semantics | Preserved: capability failure never discards other valid evidence; failures are reported in `not_captured` instead of being hidden. | `test_reason_partial_failure_marks_not_captured_and_keeps_evidence`, `test_perceive_real_orchestrator_partial_result_and_validation_warning` |
| Public error contract | No new error type, code or route behaviour; `VIRLInferenceError` taxonomy/messages untouched. | `tests/contract/test_error_taxonomy.py`, C1.3 transport tests |
| Custom `ResultNormalizer` implementations | Still supported even when they return non-`AnalysisResult` objects. | `test_analyze_routes_and_normalizes`, `test_image_service_custom_normalizer_contract_unchanged` |
| Service call signatures | Only keyword-only optional `parent_evidence_ids` added; positional calls and test doubles are unaffected. | All five existing service test files pass unmodified |
| VLM cache | Key computation unchanged (now receives the already-computed digest instead of recomputing it); cache-hit results are still returned identically. | `test_vlm_cache_*`, `test_image_service_cache_hit_records_real_cache_transformation` |
| Dependencies / resources | No new package, no new model instance, no duplicate inference, no database, no background watcher. | `mypy`/`ruff` gates; resource table in the test report |

## 2. Additive surface introduced by C1.4

| Surface | Addition | Why it is safe |
|---------|----------|----------------|
| `AnalysisResult.provenance` | Optional domain provenance | Default `None`; serializers unchanged |
| Document/layout/colour/video result dicts | `provenance`; `source_evidence`; video also `evidence`, per-frame `evidence_id`/`parent_evidence_ids` | New keys only; existing keys and values untouched |
| `reason()` result | `provenance`, `evidence_envelope` | New keys only |
| MCP `uvie_analyze_video` result | `provenance`, `source_evidence`, `evidence`, `frames`, optional `timeline[].parent_evidence_ids` | New keys only; `source`, `sampling`, `timeline`, `vlm_used`, `limitations` unchanged |
| `finding_to_claim_with_diagnostics()` | `parent_evidence_ids` listed in `preserved_fields` | Diagnostics metadata only; no assertion on the previous list exists (verified by grep) |
| `default_dependencies` | `on_diagnostics=diagnostics_callback()` on the single reliable adapter | The C1.3 callback hook already existed; failure of the callback is swallowed by C1.3 and cannot break inference |

## 3. Compatibility decisions that required evidence (not preference)

1. **v2.0 perception payload left without provenance.** Four existing tests compare complete
   payloads across two independent runs, normalising only UUIDs and `timing_ms`-style keys
   (`test_c1_1_mcp_orchestrator_wiring.py::_normalize`, `test_c1_2…::_normalize`). Real provenance
   timestamps/durations and the envelope's required `timestamp` field cannot be equal across runs,
   and the MCP legacy fallback constructs its own `OpenCVLayoutAnalyzer`, so it cannot mirror the
   orchestrator's service provenance. Adding provenance there would either break those tests or
   require weakening them — both rejected.
2. **Historical measurement channels are projected** with `without_provenance()` in the orchestrator
   *and* in the MCP legacy fallback, because both embed raw service results as measurement values.
   Without the projection, the new keys would leak into the v2.0 payload and break parity.
3. **MCP legacy v1 tools (`uvie_analyze_layout`, `uvie_visual_question`, `uvie_analyze_image`)
   keep their frozen response schema.** Their provenance is available on the domain result and via
   the shared services; REST equivalents that already return service dicts expose it directly.
4. **Legacy image-service doubles are not forced into the new signature.** MCP per-frame VLM calls
   pass `parent_evidence_ids` only when the injected service is a real `ImageAnalysisService`.

## 4. Git state

- No commit, push, merge, reset, clean, or deletion of untracked files was performed.
- `git status --short` shows only the pre-existing Phase A/B/C1.1–C1.3 modifications plus the C1.4
  files listed in the implementation report (§8). HEAD remains
  `77f57cd7ad4359adb3761015608520e566f14b51`.
