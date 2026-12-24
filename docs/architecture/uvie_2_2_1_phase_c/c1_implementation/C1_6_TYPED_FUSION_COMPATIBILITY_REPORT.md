# C1.6 — Typed Fusion Compatibility Report

## 1. Compatibility approach

- `FusedEvidence` remains the primary typed result.
- `to_dict()` remains the legacy dictionary representation and now includes `indeterminate`.
- `to_legacy_dict()` is an explicit compatibility alias.
- `to_typed()` returns the same typed object.
- `from_legacy_dict()` reconstructs a typed result from a legacy dictionary.
- `fuse_typed()` is an explicit typed entry point and returns the same object as `fuse()`.

## 2. Preserved behavior

- Existing `fuse()` behavior is preserved for current callers.
- Provenance, validation warnings, partial results and conflict diagnostics are preserved.
- No existing dictionary key or value type was silently changed.
- Conflict detection now reports `indeterminate` results explicitly rather than hiding them.

## 3. Tests

- `tests/unit/test_c1_6_typed_fusion_compatibility.py`
- `tests/unit/test_b6_evidence_fusion_integration.py`
- Full suite passes.
