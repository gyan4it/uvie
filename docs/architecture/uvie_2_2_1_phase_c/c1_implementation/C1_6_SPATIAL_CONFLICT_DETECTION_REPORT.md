# C1.6 — Spatial Conflict Detection Report

## 1. Implementation

- `compare_bboxes()` parses list/tuple/dict/object boxes and reports:
  `identical`, `contains`, `contained`, `overlap`, `disjoint`, or `indeterminate`.
- Invalid boxes, zero-area boxes and incompatible coordinate spaces are handled explicitly.
- `detect_spatial_conflicts()` reports `spatial_mismatch` only when CV evidence is present and no
  compatible overlap exists.
- Coordinate-space mismatches produce `spatial_indeterminate` with reason
  `incompatible_coordinate_space`.
- A comparison limit prevents unbounded all-to-all work; excess comparisons are reported as
  `spatial_indeterminate` with reason `comparison_limit_exceeded`.

## 2. Defensibility

- IoU is reported as a geometric similarity signal, not as proof of contradiction.
- Overlap, containment and identical boxes do not by themselves create conflicts.
- Different coordinate spaces are never compared as if they were identical.
- Different source assets or pages remain distinguishable because coordinate space and source
  identity are preserved.
- Floating-point comparisons use a 1e-9 tolerance for identity.

## 3. Tests

- `tests/unit/test_c1_6_spatial_conflicts.py` covers identical, containment, overlap, disjoint,
  invalid, zero-area, incompatible spaces and indeterminate cases.
- Existing `test_b6_evidence_fusion_integration.py` spatial tests still pass.
