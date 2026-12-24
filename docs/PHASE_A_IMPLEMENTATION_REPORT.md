# Phase A Implementation Report

**Document:** UVIE 2.2.1 Engineering Correction Specification — Phase A  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline commit:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** COMPLETE — all acceptance checks pass.

---

## 1. Files changed and reasons

| File | Change | Reason |
|---|---|---|
| `src/uvie/domain/enums.py` | Extended `Status` enum with 6 new values: PENDING, RUNNING, PARTIAL, SKIPPED, FAILED, CANCELLED. Preserved COMPLETED, ERROR. | Phase A task 1: canonical status lifecycle. |
| `src/uvie/domain/perception.py` | 1. Changed `status: str = "completed"` to `status: Status = Status.COMPLETED`. 2. Added `__post_init__` to coerce string → Status. 3. Updated `to_dict()` to handle datetime, UUID, StrEnum, and nested dataclasses. 4. Added `BBox = BoundingBox` alias (imported from models). 5. Added `Provenance.from_evidence()` classmethod. 6. Added imports: `StrEnum`, `BoundingBox`, `Status`. | Phase A tasks 2-4, 6: canonical domain contracts. |
| `src/uvie/application/perception_adapter.py` | 1. Added imports: `UUID`, `uuid4`, `SourceType`, `Status`, `Finding`. 2. Changed `to_perception_result` status field to use `Status` enum. 3. Added `finding_to_claim()` conversion function. 4. Added `claim_to_finding()` conversion function. 5. Added `_is_uuid()` helper. | Phase A tasks 5, 7: conversion functions and canonical field population. |
| `tests/unit/test_phase_a_contracts.py` | New file: 25 tests covering Status enum, BBox alias, PerceptionResult status coercion/serialization, Provenance.from_evidence, finding_to_claim, claim_to_finding, round-trip, and JSON serialization. | Phase A validation: tests for every new contract. |

### Files NOT changed (Phase A scope respected)
- `src/uvie/adapters/mcp/tools.py` — NOT modified (Phase C).
- `src/uvie/application/image_analysis_service.py` — NOT modified (Phase B).
- No orchestration extraction performed.
- No MCP/REST architecture changes.

---

## 2. Contract changes

### 2.1 Status enum (enums.py)

```python
class Status(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"       # existing
    PARTIAL = "partial"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ERROR = "error"               # existing
```

- 8 members (was 2). Existing values preserved.
- `StrEnum` ensures `Status.COMPLETED == "completed"` (backward compatible).

### 2.2 PerceptionResult.status (perception.py)

- Changed from `status: str = "completed"` to `status: Status = Status.COMPLETED`.
- Added `__post_init__` to coerce string → Status (backward compatible with existing callers passing strings).
- `to_dict()` serializes Status via `.value` (produces `"completed"`, etc.).

### 2.3 BBox alias (perception.py)

- `BBox = BoundingBox` (imported from `models.py`).
- Verified: identical fields, types, defaults, and order.
- `BBox is BoundingBox` is True. Mypy sees them as identical.

### 2.4 Provenance.from_evidence (perception.py)

- Classmethod that creates `Provenance` from an `Evidence` record.
- Maps `method`, `engine` (default "unknown"), `model_id`, `coordinate_space`, `source_hash`, `preprocessing`.
- Documents that `Evidence` does not carry full lineage (engine, model_id default to "unknown"/None).

### 2.5 Conversion functions (perception_adapter.py)

- `finding_to_claim(finding: Finding) -> Claim`: Maps description→statement, source_type→source, confidence, evidence_refs (UUID→str). Documents non-mappable fields (category, label, attributes).
- `claim_to_finding(claim: Claim) -> Finding`: Maps statement→description/label, source→source_type (best effort), confidence, evidence_refs (str→UUID, only valid UUIDs). Documents non-mappable fields (status, confidence_basis stored in attributes).
- `_is_uuid()` helper for safe UUID parsing.

### 2.6 to_perception_result (perception_adapter.py)

- Changed `status` field from `legacy.status.value` (str) to `legacy.status` (Status enum).
- Backward compatible: Status is StrEnum, so `== "completed"` still works.

### 2.7 to_dict() (perception.py)

- Added `datetime` → ISO 8601 string conversion.
- Added `StrEnum` → `.value` conversion (before generic `hasattr(obj, "value")` check).
- Added `UUID` → `str` conversion (already present).
- Nested dataclasses, lists, and dicts are recursively converted.

---

## 3. Backward-compatibility assessment

| Change | Backward compatible? | Evidence |
|---|---|---|
| Status enum extended | Yes | Existing values (COMPLETED, ERROR) unchanged. New values are additive. |
| PerceptionResult.status: str → Status | Yes | `__post_init__` coerces strings. `Status.COMPLETED == "completed"` (StrEnum). Existing test `assert result.status == "completed"` still passes. |
| PerceptionResult(status="completed") | Yes | `__post_init__` coerces "completed" → Status.COMPLETED. |
| BBox = BoundingBox alias | Yes | Identical constructor. `BBox(...)` and `BoundingBox(...)` produce equal objects. |
| finding_to_claim / claim_to_finding | Yes | New functions, no existing call sites changed. |
| Provenance.from_evidence | Yes | New classmethod, no existing call sites changed. |
| to_perception_result status field | Yes | Returns Status instead of str, but Status is StrEnum so comparison works. |

**No breaking changes.** All 423 existing tests pass without modification.

---

## 4. Tests added and results

### New test file: `tests/unit/test_phase_a_contracts.py`

25 tests added:

| Test class/group | Count | Coverage |
|---|---|---|
| Status enum values | 3 | All 8 values present, existing preserved, StrEnum |
| BBox alias | 3 | Identity, construction, coordinate space |
| PerceptionResult status | 5 | Default, coercion from string, invalid string raises, to_dict serialization, nested to_dict |
| Provenance.from_evidence | 2 | Basic, with engine (defaults) |
| finding_to_claim | 3 | Basic, empty description fallback, no description/label fallback |
| claim_to_finding | 5 | Basic, UUID claim_id, non-UUID claim_id, invalid source, evidence_refs |
| Round-trip | 1 | Finding → Claim → Finding preserves data |
| to_perception_result status | 1 | Status enum returned |
| JSON serialization | 2 | json.dumps works, datetime serialized as ISO string |

### Test results

- **Baseline:** 423 tests passed (before Phase A).
- **Final:** 448 tests passed (+25 new). 3 warnings (unchanged).
- No tests were modified or deleted.

---

## 5. Full validation output summary

| Gate | Command | Result |
|---|---|---|
| Ruff (src + tests) | `ruff check src tests` | 0 errors |
| Ruff format | `ruff format --check src tests` | 0 files |
| Mypy (src) | `mypy src` | 0 errors (74 files) |
| Pytest | `pytest` | 448 passed, 3 warnings |
| JSON serialization | `json.dumps(pr.to_dict())` | No error |
| Compatibility | Existing tests pass unchanged | 423/423 pass |

---

## 6. Known limitations

1. **Provenance.from_evidence() has limited data.** `Evidence` does not carry `engine`, `model_id`, `source_hash`, or `coordinate_space`. These default to "unknown"/None. Full provenance requires extending `Evidence` (Phase B/C).

2. **finding_to_claim / claim_to_finding are lossy.** Fields like `category`, `label`, `attributes` (Finding) and `status`, `confidence_basis` (Claim) are not fully preserved in both directions. Documented in function docstrings.

3. **Status coercion only handles strings.** `__post_init__` coerces `str` → `Status`. Other types (int, None) are not handled. This is intentional — only string coercion is needed for backward compatibility.

4. **to_dict() uses `default=str` fallback in json.dumps.** The `to_dict()` method itself produces JSON-compatible types, but callers using `json.dumps(data, default=str)` as a safety net is still recommended.

5. **No Evidence fields added.** The spec (04) originally proposed adding provenance fields to `Evidence`. This was corrected to composition (Evidence and Provenance remain separate). `Evidence` is unchanged.

---

## 7. Git diff summary

```
 src/uvie/application/perception_adapter.py | 81 ++++++++++++++++++++++++++++--
 src/uvie/domain/enums.py                   |  6 +++
 src/uvie/domain/perception.py              | 48 +++++++++++++-----
 tests/unit/test_phase_a_contracts.py       | (new file, 25 tests)
 3 files changed, 120 insertions(+), 15 deletions(-)
```

### Modified files (3):
- `src/uvie/domain/enums.py` (+6 lines): Status enum extended.
- `src/uvie/domain/perception.py` (+48/-15 lines): status type change, to_dict update, BBox alias, Provenance.from_evidence.
- `src/uvie/application/perception_adapter.py` (+81/-2 lines): imports, conversion functions, to_perception_result update.

### New files (1):
- `tests/unit/test_phase_a_contracts.py` (25 tests).

### Untracked (pre-existing from spec phase):
- `docs/architecture/uvie_2_2_1_correction/` (11 spec documents).

---

## 8. Confirmation that no Phase B/C work was performed

- **No orchestration extraction.** `_run_unified_pipeline` remains in tools.py unchanged.
- **No router consolidation.** `DefaultTaskRouter` and `_FakeTaskRouter` remain.
- **No MCP/REST architecture changes.** Transport adapters unchanged.
- **No cache changes.** VLM cache still skips findings.
- **No VIRL wiring.** VIRL remains test-only.
- **No tools.py changes.** PDF handler unchanged.
- **No image_analysis_service changes.** Layout special-case remains.

Phase A scope was strictly limited to domain contracts and adapter conversion functions.

---

## Acceptance check summary

| Gate | Requirement | Result |
|---|---|---|
| Status enum | 8 values, existing preserved | ✅ Pass |
| PerceptionResult.status | StrEnum, coercion, serialization | ✅ Pass |
| BBox alias | Identity, construction, coordinate space | ✅ Pass |
| Conversion functions | finding_to_claim, claim_to_finding, round-trip | ✅ Pass |
| Provenance.from_evidence | Factory method works | ✅ Pass |
| to_dict() | JSON-serializable, datetime, UUID, enum | ✅ Pass |
| Backward compat | 423 existing tests pass unchanged | ✅ Pass |
| Ruff | 0 errors | ✅ Pass |
| Mypy | 0 errors | ✅ Pass |
| Format | 0 issues | ✅ Pass |
| Test count | 448 (423 + 25 new) | ✅ Pass |

**Phase A is COMPLETE. All acceptance checks pass.**

---

*Phase A implementation report. Waiting for explicit authorization before Phase B.*