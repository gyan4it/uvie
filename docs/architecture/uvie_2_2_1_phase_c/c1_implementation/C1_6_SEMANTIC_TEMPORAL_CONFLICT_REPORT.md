# C1.6 — Semantic and Temporal Conflict Detection Report

## 1. Semantic conflict detection

- `detect_semantic_conflicts()` compares only items with aligned entity and property fields.
- Numeric values use an explicit tolerance and unit-family compatibility.
- Supported unit families: length and mass. Incompatible units produce indeterminate results.
- Missing values produce `semantic_indeterminate` with reason `missing_value`.
- Different entities or properties are not compared.
- No LLM or paid API is used.

## 2. Temporal conflict detection

- `detect_temporal_conflicts()` validates interval ordering and negative durations.
- Conflicting observations at the same event time are reported.
- Video frame duplicate timestamps and out-of-order timestamps are reported.
- Missing frame timestamps and missing event timestamps are indeterminate.
- Timezone-aware ISO timestamps are normalised to UTC before comparison.
- Event time is distinguished from processing time.
- Different observation times do not by themselves create contradictions.

## 3. Tests

- `tests/unit/test_c1_6_semantic_conflicts.py`
- `tests/unit/test_c1_6_temporal_conflicts.py`
- Existing B6 fusion tests still pass.
