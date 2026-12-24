# Phase B Cross-Stage Integration Audit

**Document:** UVIE 2.2.1 Phase B — Cross-Stage Integration Audit  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`

---

## 1. Cross-stage integration matrix

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Identity survives conversions | **PASS** | `finding_to_claim()` uses `str(finding.finding_id)`. `claim_to_finding()` uses `UUID(claim.claim_id)` if valid. Round-trip test `test_finding_claim_roundtrip` passes. `str_id` property provides stable string ID. |
| 2 | Parent references preserved | **PASS** | `parent_evidence_ids` field on Finding, Claim, Region, TextBlock, Measurement, Evidence. Conversion functions carry over `parent_evidence_ids`. Test `test_conversion_preserves_parent_refs` passes. |
| 3 | Provenance not fabricated | **PASS** | `Provenance.from_evidence()` defaults engine="unknown", model_id=None, source_hash=None. Docstring documents limitation. `ProvenanceRecord.from_domain_provenance()` uses getattr with defaults. |
| 4 | Conversion losses reported | **PASS** | `ConversionResult` dataclass with preserved/transformed/omitted/unavailable/warnings/errors fields. 5 `*_with_diagnostics()` functions. Tests verify diagnostic accuracy. |
| 5 | Relationship semantics consistent | **PASS** | 6 `EvidenceRelationType` values. `GraphEdge.relation` accepts str or enum. `to_dict()` serializes enum to string. Unknown strings preserved. |
| 6 | Invalid evidence excluded before fusion | **PASS** | `EvidenceValidator.validate()` called in `VisualReasoningOrchestrator.reason()`. ERROR-level evidence excluded. Test `test_validator_excludes_error_evidence` passes. |
| 7 | Warning-level evidence eligible with warnings | **PASS** | WARNING-level → `is_eligible=True`. Included in fusion with warnings. Test `test_validator_allows_valid_evidence` passes. |
| 8 | Partial results preserve valid evidence | **PASS** | One engine failure does not discard other evidence. `test_fusion_partial_no_crash` passes. Limitations list captures failures. |
| 9 | Fusion does not claim unsupported certainty | **PASS** | VLM claims remain `model_inferred`. Cross-validation is correlation (substring match), not proof. Conflicts surfaced, not resolved. |
| 10 | No duplicate/conflicting orchestration | **PASS** | VisualReasoningOrchestrator enhanced (not replaced). MCP `_run_unified_pipeline` unchanged (Phase C). No new orchestration paths. |

---

## 2. Detailed findings

### 2.1 Identity survival (Finding → Claim → Finding)

- `Finding.finding_id` is UUID. `Claim.claim_id` is str.
- `finding_to_claim()`: `claim_id = str(finding.finding_id)` (lossless for UUID).
- `claim_to_finding()`: `finding_id = UUID(claim.claim_id) if valid else uuid4()` (lossy for non-UUID).
- `str_id` property provides stable string ID without type change.
- **Verdict:** Identity survives for UUID-based IDs. Non-UUID claim_ids generate new UUID (documented limitation).

### 2.2 Parent reference propagation

- `parent_evidence_ids: list[str]` on Finding, Claim, Region, TextBlock, Measurement, Evidence.
- `finding_to_claim()` carries over `parent_evidence_ids`.
- `claim_to_finding()` carries over `parent_evidence_ids`.
- `Provenance.from_evidence()` carries over `parent_evidence_ids`.
- **Verdict:** Parent references preserved through all conversions.

### 2.3 Provenance integrity

- Domain `Provenance` is authoritative (12 fields).
- `ProvenanceRecord` is derived (Pydantic model).
- `from_domain_provenance()` converts domain → record.
- `to_domain_provenance()` converts record → domain (with fallbacks).
- `Provenance.from_evidence()` creates provenance from Evidence (limited data, engine="unknown").
- No fabrication: unknown fields are "unknown"/None.
- **Verdict:** Provenance is not fabricated. Conversion is lossy but documented.

### 2.4 Conversion diagnostics

- `ConversionResult` dataclass (11 fields) captures preserved/transformed/omitted/unavailable/warnings/errors.
- 5 `*_with_diagnostics()` functions.
- Existing functions unchanged (return single object).
- **Verdict:** Conversion losses are reported. No silent discard.

### 2.5 Relationship semantics

- 6 relationship types defined in `EvidenceRelationType` enum.
- `GraphEdge.relation` accepts `str | EvidenceRelationType`.
- Unknown strings preserved (not converted to enum).
- `to_dict()` serializes enum to string.
- **Verdict:** Relationship semantics consistent. Legacy compat maintained.

### 2.6 Validation enforcement

- `EvidenceValidator.validate()` checks identity, source, confidence, coordinates, provenance, parent refs, schema version.
- ERROR → ineligible. WARNING → eligible with warnings. INFO → advisory.
- `validate_collection()` adds duplicate ID detection.
- `validate_graph()` checks node/edge refs, unknown relations, cycles, self-links.
- **Verdict:** Invalid evidence excluded before fusion. Validation does not mutate input.

### 2.7 Fusion integrity

- `EvidenceFusion.fuse()` accepts typed inputs (Measurement, TextBlock, Claim) via `_to_dict()`.
- Numeric conflict: VLM count vs OCR count.
- Spatial conflict: bbox overlap check.
- Cross-validation: substring matching (correlation, not proof).
- Provenance tracks cv_count, ocr_count, vlm_count, conflict_count, cross_validated_count.
- **Verdict:** Fusion does not claim unsupported certainty. VLM claims remain model_inferred.

### 2.8 No duplicate orchestration

- `VisualReasoningOrchestrator.reason()` enhanced (not replaced).
- MCP `_run_unified_pipeline` unchanged (Phase C).
- REST `analyze_image` unchanged (Phase C).
- No new orchestration paths created.
- **Verdict:** No duplicate or conflicting orchestration introduced.

---

## 3. Integration gaps (not defects, deferred)

| Gap | Description | Deferred to |
|---|---|---|
| VIRL not wired | VIRL available but not called in production | Phase C |
| Orchestrator not wired into MCP/REST | `_run_unified_pipeline` still used | Phase C |
| Provenance capture not wired | Domain fields exist but no production code populates them | B6/Phase C |
| Typed relationships not in graph construction | `build_perception_graph` uses free-form strings | B6/Phase C |
| EvidenceEnvelope not consumed | No production caller | Phase C |
| Semantic/temporal conflicts | Not implemented | Phase C |

---

## 4. Conclusion

All 10 cross-stage integration requirements pass. No duplicate orchestration introduced. Phase B components are correctly designed and tested but not yet wired into production (Phase C scope).

**Cross-stage integration: PASS WITH LIMITATIONS.** (Limitations are Phase C scope items, not Phase B defects.)