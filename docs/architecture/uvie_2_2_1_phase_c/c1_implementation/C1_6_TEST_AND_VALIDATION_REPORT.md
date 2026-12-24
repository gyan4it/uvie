# C1.6 — Test and Validation Report

## 1. Required validation gates (exact commands and results)

| Gate | Command | Result |
|------|---------|--------|
| Full test suite | `.venv\Scripts\python.exe -m pytest -q` | **824 passed, 3 warnings** in 28.01 s |
| Lint | `.venv\Scripts\python.exe -m ruff check src tests` | **All checks passed!** |
| Format | `.venv\Scripts\python.exe -m ruff format --check src tests` | **156 files already formatted** |
| Types | `.venv\Scripts\python.exe -m mypy src` | **Success: no issues found in 79 source files** |

Baseline comparison: C1.5 ended at **806 passed**. C1.6 adds **18 tests** and loses none:
806 + 18 = 824. No existing test was deleted, skipped, renamed or weakened.

## 2. Focused regression selection

Focused C1.6/C1.5/PDF/document/provenance/MCP/REST/C1.1–C1.4/Phase A/B1–B6 suite:

`527 passed, 2 warnings` in 18.38 s.

## 3. New tests

- `tests/unit/test_c1_6_spatial_conflicts.py` — 3 tests.
- `tests/unit/test_c1_6_semantic_conflicts.py` — 3 tests.
- `tests/unit/test_c1_6_temporal_conflicts.py` — 4 tests.
- `tests/unit/test_c1_6_typed_fusion_compatibility.py` — 2 tests.
- `tests/unit/test_c1_6_final_integration.py` — 6 tests.

Total new C1.6 tests: 18.

## 4. Resource measurements

No new heavyweight dependency or model instance was introduced. Existing resource gates, retry
budgets, deadlines, temp cleanup and path validation remain enforced. Conflict detection uses bounded
pairwise comparison with a 10,000 comparison limit per detector.

## 5. Final gate output (verbatim tails)

```
824 passed, 3 warnings in 28.01s
All checks passed!
156 files already formatted
Success: no issues found in 79 source files
527 passed, 2 warnings in 18.38s
```
