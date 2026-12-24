# B1 Evidence Identity Implementation Report

**Document:** UVIE 2.2.1 Phase B — Stage B1  
**Date:** 2026-12-20  
**Repository:** `C:\UVIE\uvie`  
**Branch:** `feature/p15-security-release`  
**Baseline HEAD:** `77f57cd7ad4359adb3761015608520e566f14b51`  
**Status:** COMPLETE — all acceptance checks pass.

---

## 1. Design decisions implemented

1. `Finding.finding_id` remains UUID internally (no type change).
2. `Evidence.evidence_id` remains UUID internally (no type change).
3. Added `str_id` property to `Finding` and `Evidence` (read-only, returns `str(uuid)`).
4. Added `parent_evidence_ids: list[str]` field to `Finding`, `Evidence`, `Claim`, `Region`, `TextBlock`, `Measurement` (additive, with default empty list).
5. CacheManager path traversal defensive fix (sanitize cache keys).
6. Conversion functions updated to preserve `parent_evidence_ids`.

## 2. Files modified

| File | Change |
|---|---|
| `src/uvie/domain/models.py` | Added `parent_evidence_ids` field and `str_id` property to `Finding` and `Evidence`. |
| `src/uvie/domain/perception.py` | Added `parent_evidence_ids` field to `Claim`, `Region`, `TextBlock`, `Measurement`. |
| `src/uvie/application/perception_adapter.py` | Updated `finding_to_claim()` and `claim_to_finding()` to preserve `parent_evidence_ids`. |
| `src/uvie/application/cache.py` | Added path traversal protection in `_path()`. |
| `tests/unit/test_b1_evidence_identity.py` | New file: 24 tests covering identity, parent-child, cache security, Phase A regression. |

### Files NOT changed
- No orchestration extraction.
- No EvidenceFusion changes.
- No VIRL wiring.
- No JobQueue changes.
- No EvidenceEnvelope changes.
- No B2+ work.

## 3. Identity behavior before and after

### Before
- `Finding.finding_id` is UUID. `Claim.claim_id` is str. Conversion via `str()` / `UUID()` with fallback (lossy for non-UUID strings).
- No `str_id` property. Callers use `str(finding.finding_id)` manually.
- No parent-child relationships.

### After
- `Finding.finding_id` remains UUID. `Claim.claim_id` remains str.
- `str_id` property provides stable string representation.
- `parent_evidence_ids: list[str]` field enables traceability.
- Conversion preserves `parent_evidence_ids` in both directions.
- No new identity generation during conversion (existing IDs preserved).

## 4. Parent-child relationship rules

- `parent_evidence_ids: list[str]` — list of parent evidence IDs (str, UUID4 format).
- Default: empty list (no parents).
- Mutable defaults: safe (field(default_factory=list)).
- No self-references: conversion does not add the entity's own ID to its parent list.
- No recursive graphs: parent references are flat string IDs, not object references.
- Missing/unknown parents: represented as string IDs (not validated in B1; validation in B5).
- Entities without parent references: Evidence, Finding, Claim, Region, TextBlock, Measurement all support it. PerceptionResult does not need it (it's a container, not evidence).

## 5. Cache security fix

**Finding:** CacheManager._path() used key directly as filename. Path traversal possible if attacker-controlled key passed. Not exploitable in production (keys always from fingerprint()), but defensive hardening justified.

**Fix:** Added validation in `_path()`:
- Rejects keys containing `..`, `/`, `\`, or null bytes.
- Validates that `Path(key).name == key` (no directory components).
- Raises `ValueError` on invalid keys.

**Tests:** 6 cache security tests (traversal, absolute, backslash, valid, null byte, put/get).

## 6. Test results

| Gate | Result |
|---|---|
| Focused B1 tests | 24 passed |
| Full pytest | 530 passed, 3 warnings |
| Ruff | 0 errors |
| Format | 0 issues |
| Mypy | 0 errors (74 files) |

Baseline: 506 tests. Final: 530 tests (+24 new).

## 7. Phase A regression results

All 83 Phase A contract tests pass. No regressions.

## 8. Remaining limitations

1. `parent_evidence_ids` is not populated by any production code yet (adapters don't set it). B6 will wire this.
2. `str_id` property is read-only (not serialized automatically). Callers must use it explicitly.
3. Cache security fix is defensive only. Normal usage already safe.
4. No conversion diagnostics (B3).
5. No evidence relationships (B4).
6. No evidence validation (B5).

## 9. Git status

```
## feature/p15-security-release...origin/feature/p15-security-release
 M src/uvie/application/cache.py
 M src/uvie/application/perception_adapter.py
 M src/uvie/domain/enums.py
 M src/uvie/domain/models.py
 M src/uvie/domain/perception.py
?? docs/ (reports + spec docs + B1 report)
?? tests/unit/test_b1_evidence_identity.py
?? tests/unit/test_phase_a_contracts.py
```

- HEAD: `77f57cd` (unchanged)
- 5 modified source files (3 Phase A + 2 B1)
- No commits made

## 10. Acceptance matrix

| Gate | Requirement | Result |
|---|---|---|
| Identity | UUID preserved, str_id stable | ✅ Pass (4 tests) |
| Parent-child | Default empty, no shared mutable, multiple, no self-parent | ✅ Pass (10 tests) |
| Conversion | Identity preserved, parent refs propagated | ✅ Pass (2 tests) |
| Cache security | Traversal rejected, valid keys work, containment enforced | ✅ Pass (6 tests) |
| Phase A regression | All 83 tests pass | ✅ Pass |
| Ruff | 0 errors | ✅ Pass |
| Mypy | 0 errors | ✅ Pass |
| Format | 0 issues | ✅ Pass |
| Full suite | 530 passed | ✅ Pass |

**B1 PASS WITH LIMITATIONS**

All acceptance checks pass. Known limitations documented (parent_evidence_ids not populated by production code yet, no conversion diagnostics, no evidence relationships, no validation).

---

*B1 implementation report. Waiting for explicit authorization before B2.*