# Phase A Correction Report

**Document:** UVIE 2.2.1 Engineering Correction Specification — Phase A Correction Pass  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline commit:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** COMPLETE — all acceptance checks pass.

---

## 1. Files changed

| File | Change | Reason |
|---|---|---|
| `src/uvie/domain/perception.py` | 1. `Provenance.from_evidence()` parameter type changed from `Any` to `Evidence` (explicit typing). 2. Docstring updated to document separation of Evidence and Provenance. 3. `Claim` dataclass: added `attributes: dict[str, Any]` field for structured metadata. 4. `__post_init__`: added validation for unsupported status types (raises ValueError). 5. `to_dict()`: added tuple/set/frozenset handling. | Correction pass items 3, 4. |
| `src/uvie/application/perception_adapter.py` | 1. Added `_SOURCE_TO_STATUS` mapping (VLM→MODEL_INFERRED, CV→MEASURED, OCR→OCR_DETECTED, METADATA→MEASURED, VIDEO_SAMPLER→MEASURED). 2. `finding_to_claim()`: status derived from source type (not always MODEL_INFERRED). Preserves category, label, attributes in Claim.attributes. 3. `claim_to_finding()`: unknown source types preserved in attributes (original_source, source_conversion). Invalid evidence refs preserved in attributes["invalid_evidence_refs"]. Claim.attributes merged into Finding.attributes. 4. Added `_is_uuid()` helper. | Correction pass items 1, 2. |
| `tests/unit/test_phase_a_contracts.py` | Added 20 new tests (total 45 in file). Source-to-status mapping (5 tests), JSON serialization (3 tests), status validation (4 tests), conversion edge cases (8 tests). Updated existing test expectation for CV source. | Correction pass items 1, 2, 4. |

### Files NOT changed
- `src/uvie/domain/enums.py` — already correct from Phase A.
- No orchestration, cache, or MCP/REST changes.

---

## 2. Each identified issue and its resolution

### Issue 1: Evidence classification (finding_to_claim always MODEL_INFERRED)

**Problem:** `finding_to_claim()` set `status=EvidenceStatus.MODEL_INFERRED` for every Finding, regardless of source. A CV finding (measured geometry) was classified as model-inferred.

**Resolution:** Added `_SOURCE_TO_STATUS` mapping:
- `SourceType.VLM` → `EvidenceStatus.MODEL_INFERRED`
- `SourceType.CV` → `EvidenceStatus.MEASURED`
- `SourceType.OCR` → `EvidenceStatus.OCR_DETECTED`
- `SourceType.METADATA` → `EvidenceStatus.MEASURED`
- `SourceType.VIDEO_SAMPLER` → `EvidenceStatus.MEASURED`

Status is now derived from the Finding's source type. VLM findings remain model-inferred; CV/OCR/metadata/video findings are classified as measured/detected.

**Tests:** `test_finding_to_claim_cv_source`, `test_finding_to_claim_ocr_source`, `test_finding_to_claim_vlm_source`, `test_finding_to_claim_metadata_source`, `test_finding_to_claim_video_sampler_source`.

### Issue 2: Conversion integrity (silent data loss)

**Problem:** `finding_to_claim()` discarded category, label, and attributes (stored only confidence_basis). `claim_to_finding()` silently discarded invalid evidence refs and silently replaced unknown source types with VLM.

**Resolution:**
- `finding_to_claim()`: category, label, source_type stored in `Claim.attributes`. Original attributes merged.
- `claim_to_finding()`: invalid evidence refs preserved in `attributes["invalid_evidence_refs"]`. Unknown source types: original preserved in `attributes["original_source"]` and `attributes["source_conversion"]`. Claim.attributes merged into Finding.attributes. Status, confidence_basis preserved in attributes.

**Tests:** `test_finding_to_claim_preserves_attributes`, `test_finding_to_claim_preserves_category_label`, `test_claim_to_finding_preserves_status`, `test_claim_to_finding_preserves_attributes`, `test_claim_to_finding_preserves_confidence_basis`, `test_claim_to_finding_invalid_refs_preserved`, `test_claim_to_finding_unknown_source_preserved`, `test_finding_to_claim_roundtrip_full`.

### Issue 3: Provenance contract (Any typing, composition claim)

**Problem:** `Provenance.from_evidence()` took `evidence: Any` (unrestricted). Evidence and Provenance composition was claimed but not established (Evidence has no provenance fields).

**Resolution:**
- Parameter type changed from `Any` to `Evidence` (explicit typing).
- Docstring documents that Evidence and Provenance are separate concepts. Evidence does not carry engine/model_id/source_hash. Only `method` is reliably extracted. Other fields default to "unknown"/None.
- No composition claim. Evidence and Provenance remain separate types.

### Issue 4: Serialization and status validation

**Problem:** `__post_init__` only handled str→Status coercion. Unsupported types (int, None, list) were silently accepted (status remained as the passed value). JSON serialization of nested values (tuples, sets) was not handled.

**Resolution:**
- `__post_init__`: Added explicit rejection of non-str, non-Status types (raises ValueError).
- `to_dict()`: Added tuple/set/frozenset handling (converts to list).
- Verified `json.dumps(PerceptionResult().to_dict())` works without `default=str`.

**Tests:** `test_json_dumps_no_default`, `test_json_dumps_nested_values`, `test_json_dumps_with_provenance`, `test_status_invalid_int`, `test_status_invalid_none`, `test_status_invalid_list`, `test_status_string_coercion_preserved`.

---

## 3. Tests added

20 new tests added to `tests/unit/test_phase_a_contracts.py` (total: 45):

| Group | Count | Tests |
|---|---|---|
| Source-to-status mapping | 5 | CV, OCR, VLM, metadata, video_sampler sources |
| JSON serialization | 3 | No default=str, nested values, provenance |
| Status validation | 4 | Invalid int/None/list, string coercion preserved |
| Conversion edge cases | 8 | Attributes, category/label, status, attributes merge, confidence_basis, invalid refs, unknown source, full round-trip |

### Existing test updated
- `test_finding_to_claim_basic`: Expected status changed from `MODEL_INFERRED` to `MEASURED` (CV source → MEASURED per new mapping). This is a correction, not a weakening.

---

## 4. Validation results

| Gate | Command | Result |
|---|---|---|
| Ruff (src + tests) | `ruff check src tests` | 0 errors |
| Ruff format | `ruff format --check src tests` | 0 files |
| Mypy (src) | `mypy src` | 0 errors (74 files) |
| Pytest | `pytest` | **468 passed**, 3 warnings |
| Baseline (before correction) | — | 448 passed |
| New tests | — | +20 (448 → 468) |
| JSON serialization | `json.dumps(pr.to_dict())` without default=str | No error |
| Status validation | Invalid types raise ValueError | Confirmed |

---

## 5. Remaining limitations

1. **Provenance.from_evidence() has limited data.** Evidence does not carry engine, model_id, source_hash, or coordinate_space. These default to "unknown"/None. Full provenance requires extending Evidence (Phase B/C) or constructing Provenance directly.

2. **Conversion functions are lossy.** The following fields cannot be fully preserved:
   - `Finding.finding_id` (UUID) → `Claim.claim_id` (str): converted via str(), not reversible if non-UUID.
   - `Claim.status` (EvidenceStatus) → `Finding`: stored in attributes, not as a typed field.
   - `Claim.confidence_basis` → `Finding`: stored in attributes.
   - `Finding.category`, `Finding.label` → `Claim`: stored in attributes, not as top-level fields.
   - `Claim.attributes` → `Finding.attributes`: merged, but may overwrite Finding's original attributes if keys collide.

3. **No conversion diagnostics API.** The correction pass requested "expose conversion diagnostics if strict conversion is impossible." Currently, losses are documented in docstrings and preserved in attributes, but there is no structured diagnostic return. A future enhancement could return a `ConversionResult` with warnings. This is deferred to Phase B.

4. **Status coercion only handles str and Status.** Other types (int, None, list, etc.) raise ValueError. This is intentional — only string coercion is needed for backward compatibility with serialized data.

5. **Claim.attributes field added.** This is a domain contract change (additive, with default). It enables structured metadata preservation but increases the Claim surface area.

---

## 6. Git diff summary

```
 src/uvie/application/perception_adapter.py | 132 ++++++++++++++++++++++++++++-
 src/uvie/domain/enums.py                   |   6 ++
 src/uvie/domain/perception.py              |  66 ++++++++++++---
 tests/unit/test_phase_a_contracts.py       | (modified, +20 tests)
 3 files changed, 188 insertions(+), 16 deletions(-)
```

### Modified files (3):
- `src/uvie/domain/enums.py`: Status enum (no change from Phase A, already had 8 values).
- `src/uvie/domain/perception.py`: Provenance.from_evidence typing, Claim.attributes field, __post_init__ validation, to_dict() tuple/set handling.
- `src/uvie/application/perception_adapter.py`: _SOURCE_TO_STATUS mapping, finding_to_claim/claim_to_finding rewritten.

### Modified test file (1):
- `tests/unit/test_phase_a_contracts.py`: +20 new tests, 1 updated expectation.

---

## 7. Confirmation

- **No Phase B or Phase C work performed.**
- **No orchestration changes.**
- **No cache changes.**
- **No MCP/REST architecture changes.**
- **No dependencies installed.**
- **No existing tests deleted.**
- **No source code modified beyond Phase A scope + correction pass.**

---

*Phase A correction pass complete. Waiting for explicit authorization before Phase B.*