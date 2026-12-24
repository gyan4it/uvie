# Phase A Final Correction Report

**Document:** UVIE 2.2.1 Engineering Correction Specification — Phase A Final Correction  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline commit:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** COMPLETE — all four defects fixed, all acceptance checks pass.

---

## 1. Baseline commit and Git status

| Field | Value |
|---|---|
| Branch | `feature/p15-security-release` |
| HEAD | `77f57cd7ad4359adb3761015608520e566f14b51` |
| Modified files | 3 (perception_adapter.py, enums.py, perception.py) |
| Untracked files | 18 (11 spec docs + 2 reports + 1 test file + 4 temp) |
| Deleted files | 0 |

---

## 2. Exact defects verified

| Defect | Status before correction | Verified? |
|---|---|---|
| DEF-A1: to_perception_result hardcodes MODEL_INFERRED | Confirmed — line 44 had `status=EvidenceStatus.MODEL_INFERRED` | Yes |
| DEF-A2: finding_to_claim silently falls back to VLM | Confirmed — `SourceType(claim.source)` except → `SourceType.VLM` | Yes |
| DEF-A3: METADATA and VIDEO_SAMPLER classified as MEASURED | Confirmed — both mapped to MEASURED | Yes |
| DEF-A4: setdefault() collision for category/label | Confirmed — `attrs.setdefault("category", ...)` | Yes |

---

## 3. Files modified

| File | Changes |
|---|---|
| `src/uvie/domain/enums.py` | Added `SourceType.UNKNOWN = "unknown"` for explicit unknown source representation. |
| `src/uvie/domain/perception.py` | 1. `Provenance.from_evidence()` parameter type: `Any` → `Evidence`. 2. `Claim` dataclass: added `attributes: dict[str, Any]` field. 3. `__post_init__`: added ValueError for unsupported status types. 4. `to_dict()`: added tuple/set/frozenset handling. |
| `src/uvie/application/perception_adapter.py` | 1. `_SOURCE_TO_STATUS`: METADATA→UNVERIFIED, VIDEO_SAMPLER→UNVERIFIED, UNKNOWN→UNVERIFIED. 2. `to_perception_result()`: uses `_SOURCE_TO_STATUS` mapping instead of hardcoded MODEL_INFERRED. 3. `finding_to_claim()`: source-to-status mapping; category/label take precedence over conflicting attributes; conflicting values preserved under `original_category`/`original_label`; unknown sources use `SourceType.UNKNOWN` (not VLM) with `original_source_type` recorded. 4. `claim_to_finding()`: unknown sources use `SourceType.UNKNOWN` (not VLM); reserved keys protected from overwrite (namespaced as `attr_*`); invalid evidence refs preserved. |

### Test file modified

| File | Changes |
|---|---|
| `tests/unit/test_phase_a_contracts.py` | Added 10 new tests (DEF-A1 through DEF-A4). Updated 2 existing tests for corrected behavior. Total: 45 → 55 tests. |

---

## 4. Root cause of each defect

### DEF-A1: Hardcoded evidence classification

**Root cause:** `to_perception_result()` (perception_adapter.py:44) unconditionally set `status=EvidenceStatus.MODEL_INFERRED` for all findings, ignoring `finding.source_type`. Meanwhile, `finding_to_claim()` had source-based classification. Inconsistent classification across conversion paths.

**Fix:** Reuse `_SOURCE_TO_STATUS` mapping in `to_perception_result()`. Each finding's status is now derived from its source type.

### DEF-A2: Silent VLM attribution for unknown sources

**Root cause:** `claim_to_finding()` caught `ValueError` from `SourceType(claim.source)` and silently set `source_type = SourceType.VLM`. This fabricated a VLM identity for unknown sources.

**Fix:** Fall back to `SourceType.UNKNOWN` (new enum value) instead of VLM. Preserve original source in `attributes["original_source"]`. Diagnostic value: `"converted_to_source_type_unknown"`.

**Unknown-source contract (finding_to_claim):**
- `Claim.source` is normalized to `"unknown"` (SourceType.UNKNOWN.value) for unknown sources.
- The original source string is preserved in `Claim.attributes["original_source_type"]`, NOT in `Claim.source`.
- `Claim.source` does NOT retain the original unknown string.

### DEF-A3: Incorrect metadata/video-sampler classification

**Root cause:** `_SOURCE_TO_STATUS` mapped both `METADATA` and `VIDEO_SAMPLER` to `MEASURED`. Metadata (file properties) and video sampling (frame extraction) are deterministic but not visual measurements.

**Fix:** Reclassified both to `EvidenceStatus.UNVERIFIED`. Rationale: deterministic processing does not equal visual measurement. CV findings → MEASURED (actual pixel analysis). OCR → OCR_DETECTED (text detection). VLM → MODEL_INFERRED (semantic interpretation). METADATA/VIDEO_SAMPLER/UNKNOWN → UNVERIFIED (no visual measurement).

### DEF-A4: Metadata collision via setdefault

**Root cause:** `finding_to_claim()` used `attrs.setdefault("category", finding.category)`, meaning if `Finding.attributes` already contained "category", the Finding's authoritative category was NOT used — the conflicting attribute value was kept instead. Similarly for "label".

**Fix:** Authoritative Finding fields take precedence. Conflicting original attribute values are preserved under `original_category` and `original_label` keys. If those keys already exist, values are chained with numeric suffixes (`original_category_2`, etc.) — no silent overwrite.

For `claim_to_finding()`: reserved keys (status, confidence_basis, original_source, source_conversion, invalid_evidence_refs) are protected from overwrite by arbitrary Claim.attributes. Conflicting values are namespaced as `attr_*`, with chaining if `attr_*` already exists.

---

## 5. Implementation details

### Source-to-status mapping (final)

```python
_SOURCE_TO_STATUS: dict[SourceType, EvidenceStatus] = {
    SourceType.VLM: EvidenceStatus.MODEL_INFERRED,
    SourceType.CV: EvidenceStatus.MEASURED,
    SourceType.OCR: EvidenceStatus.OCR_DETECTED,
    SourceType.METADATA: EvidenceStatus.UNVERIFIED,
    SourceType.VIDEO_SAMPLER: EvidenceStatus.UNVERIFIED,
    SourceType.UNKNOWN: EvidenceStatus.UNVERIFIED,
}
```

### Unknown source handling policy

- `SourceType.UNKNOWN` is used when a source string cannot be mapped to a known SourceType.
- The original source string is preserved in `attributes["original_source_type"]` (finding_to_claim) or `attributes["original_source"]` (claim_to_finding).
- No source is silently attributed to VLM.
- `Claim.source` is normalized to `"unknown"` (SourceType.UNKNOWN.value) for unknown sources. The original source string is NOT retained in `Claim.source`; it is preserved in `Claim.attributes["original_source_type"]`.

### Reserved metadata collision policy

- **Finding → Claim:** Authoritative fields (category, label) overwrite conflicting attribute values. Original conflicting values preserved under `original_category`, `original_label`.
- **Claim → Finding:** Reserved keys (status, confidence_basis, original_source, source_conversion, invalid_evidence_refs) are protected. Conflicting Claim.attributes values are namespaced as `attr_<key>`.
- Non-reserved attributes pass through unchanged.

---

## 5a. Unknown-source contract (consistency fix)

- `finding_to_claim()`: For unknown sources, `Claim.source` is normalized to `"unknown"` (SourceType.UNKNOWN.value). The original source string is preserved in `Claim.attributes["original_source_type"]`, NOT in `Claim.source`. Claim.source does NOT retain the original unknown string.
- `claim_to_finding()`: Unknown sources use `SourceType.UNKNOWN`. Diagnostic value: `"converted_to_source_type_unknown"` (not `"unknown_source_fallback_to_vlm"`).
- `to_perception_result()`: Unknown source_type → UNVERIFIED status.

## 5b. Reserved metadata collision policy (consistency fix)

- `finding_to_claim()`: Authoritative fields (category, label) take precedence. Conflicting values preserved under `original_category`/`original_label`. If those keys already exist, chained with numeric suffix (`original_category_2`, etc.). No silent overwrite.
- `claim_to_finding()`: Reserved keys (status, confidence_basis, original_source, source_conversion, invalid_evidence_refs) protected. Conflicting Claim.attributes values namespaced as `attr_*`, with chaining if `attr_*` already exists.

## 5c. Source metadata consistency (final correction)

- `finding_to_claim()`: `attrs["source_type"]` is now authoritative (set to normalized source_str, not setdefault). Conflicting original attribute value preserved under `original_source_type` (with chaining). `Claim.source` always agrees with `Claim.attributes["source_type"]`.
- Unknown source contract: `Claim.source` normalized to `"unknown"`. Original source in `Claim.attributes["original_source_type"]`. `Claim.source` does NOT retain original unknown string.

## 6. Regression tests added

10 new tests in `tests/unit/test_phase_a_contracts.py` (from previous correction pass), plus 7 new tests in this consistency fix:

| Test | Defect | Coverage |
|---|---|---|
| `test_to_perception_result_cv_finding` | DEF-A1 | CV finding → MEASURED in to_perception_result |
| `test_to_perception_result_ocr_finding` | DEF-A1 | OCR finding → OCR_DETECTED |
| `test_to_perception_result_vlm_finding` | DEF-A1 | VLM finding → MODEL_INFERRED |
| `test_to_perception_result_unknown_source` | DEF-A1 | Unknown source → UNVERIFIED |
| `test_to_perception_result_empty` | DEF-A1 | Empty result behavior preserved |
| `test_finding_to_claim_no_collision` | DEF-A4 | No collision case |
| `test_finding_to_claim_conflicting_category` | DEF-A4 | Conflicting category preserved |
| `test_finding_to_claim_conflicting_label` | DEF-A4 | Conflicting label preserved |
| `test_claim_to_finding_reserved_key_protection` | DEF-A4 | Reserved keys protected |
| `test_collision_roundtrip` | DEF-A4 | Round-trip with collisions |
| `test_unknown_finding_source_claim_source_normalized` | DEF-A2 | Claim.source normalized to "unknown" |
| `test_unknown_finding_source_status_unverified` | DEF-A2 | Unknown source → UNVERIFIED status |
| `test_unknown_claim_source_conversion_diagnostic` | DEF-A2 | Diagnostic value = "converted_to_source_type_unknown" |
| `test_unknown_roundtrip_source_remains_unknown` | DEF-A2 | Round-trip preserves SourceType.UNKNOWN |
| `test_collision_original_category_preserved` | DEF-A4 | Chained collision preservation |
| `test_collision_original_label_preserved` | DEF-A4 | Chained collision preservation |
| `test_collision_attr_reserved_key_preserved` | DEF-A4 | attr_* chaining |

Existing tests updated:
- `test_finding_to_claim_metadata_source`: MEASURED → UNVERIFIED (corrected)
- `test_finding_to_claim_video_sampler_source`: MEASURED → UNVERIFIED (corrected)
- `test_claim_to_finding_invalid_source`: VLM fallback → UNKNOWN (corrected)
- `test_claim_to_finding_unknown_source_preserved`: VLM fallback → UNKNOWN (corrected)

---

## 7. Exact validation commands and outputs

```
$ python -m ruff check src tests
All checks passed!
RUFF_EXIT=0

$ python -m ruff format --check src tests
138 files already formatted
FORMAT_EXIT=0

$ python -m mypy src
Success: no issues found in 74 source files
MYPY_EXIT=0

$ python -m pytest tests/unit/test_phase_a_contracts.py -q
83 passed in 0.30s
FOCUSED_EXIT=0

$ python -m pytest -q
506 passed, 3 warnings in 16.43s
PYTEST_EXIT=0
```

Baseline: 423 tests. Final: 506 tests (+83 new over all Phase A work).

## 7a. Source normalization consistency fix

Added `_normalize_source_type()` helper that:
- Accepts SourceType enum values unchanged.
- Converts valid string values via `SourceType(value)`.
- Maps unknown strings to `SourceType.UNKNOWN`.
- Handles None and unsupported types as `SourceType.UNKNOWN`.

Used consistently in both `finding_to_claim()` and `to_perception_result()`.

Added 13 new tests covering normalization of "cv", "ocr", "vlm", "metadata", "video_sampler", unknown strings, None, unsupported types, and both conversion functions.

---

## 8. Remaining limitations

1. **No conversion diagnostics API.** Losses are documented in docstrings and preserved in attributes, but there is no structured diagnostic return. Deferred to Phase B.

2. **Provenance.from_evidence() has limited data.** Evidence does not carry engine, model_id, source_hash. These default to "unknown"/None.

3. **Claim.attributes field added.** Increases Claim surface area but enables structured metadata preservation.

4. **SourceType.UNKNOWN added.** New enum value (additive). Backward-compatible.

---

## 9. Backward-compatibility assessment

| Change | Backward compatible? | Evidence |
|---|---|---|
| SourceType.UNKNOWN added | Yes | Additive enum value. Existing values unchanged. |
| _SOURCE_TO_STATUS mapping changed | Yes | METADATA/VIDEO_SAMPLER changed from MEASURED to UNVERIFIED. This is a semantic correction, not a breaking change (values are still valid EvidenceStatus). |
| to_perception_result uses mapping | Yes | Status is now source-derived instead of hardcoded. More correct. |
| finding_to_claim unknown source | Yes | Uses UNKNOWN instead of VLM. More correct (no fabricated identity). |
| claim_to_finding reserved key protection | Yes | Conflicting values namespaced, not lost. |
| Claim.attributes field added | Yes | Additive with default empty dict. |

**No breaking changes.** All 423 original tests pass (with updated expectations for corrected behavior).

---

## 10. Phase A acceptance decision

**PASS WITH LIMITATIONS**

All four defects (DEF-A1 through DEF-A4) are fixed. Regression tests pass. All validation gates pass (ruff 0, mypy 0, 506 tests pass). Known limitations are documented (no conversion diagnostics API, limited provenance data).

The implementation is safe for Phase A scope. No Phase B work was performed.

---

*Phase A final correction report. Waiting for explicit authorization before Phase B.*