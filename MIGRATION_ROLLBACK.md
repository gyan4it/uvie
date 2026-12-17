# Migration and Rollback Notes

## Current state
- Branch: feature/p15-security-release
- Commit: 63c6931 (dirty working tree with uncommitted changes)
- Python: 3.12.10
- Tests: 330 passed, 3 warnings

## Rollback
- All changes are uncommitted; `git stash` or `git checkout` can revert.
- No database or persistent state migrations.
- No new required dependencies added in this session.

## Migration
- No breaking changes introduced.
- Existing MCP/CLI/REST interfaces preserved.
- New primitives (tile_inference, preprocessing, audit granularity) are additive.

## Operating instructions
- Run `python -m pytest` for full suite.
- Run `python -m ruff check src tests` for lint.
- Run `python -m mypy src` for type check.
- Run `python benchmarks/run_benchmark.py` for benchmarks.
- Run `python -m uvie.cli doctor` for diagnostics.
