# Phase 15.1 Progress

## Status: COMPLETE

### Steps completed
1. Repository and architecture inspection — done.
2. Baseline established — 203 passed, ruff 0, mypy 0; benchmark smoke 1 passed.
3. Integration audit — table created with 23 components.
4. Real-world test matrix — PDF, image, MCP, CLI, job, comparison, audit tested.
5. VLM validation — qwen2.5vl:3b success on 0.25× image (~102.7s).
6. Resource benchmark — timing and RSS recorded for 6 operations.
7. Failure/recovery tests — 7 controlled failures tested.
8. Minimal fixes — layout foreground threshold adapted for light backgrounds; pdfplumber added for audit table counting.
9. Documentation — all 8 required files created.

### Files created
- `docs/upgrade/phase-15.1/BASELINE.md`
- `docs/upgrade/phase-15.1/PHASE_15_1_INTEGRATION_AUDIT.md`
- `docs/upgrade/phase-15.1/REAL_WORLD_TEST_RESULTS.md`
- `docs/upgrade/phase-15.1/VLM_VALIDATION_REPORT.md`
- `docs/upgrade/phase-15.1/RESOURCE_BENCHMARK.md`
- `docs/upgrade/phase-15.1/FAILURE_RECOVERY_TESTS.md`
- `docs/upgrade/phase-15.1/GAP_AND_RISK_REGISTER.md`
- `docs/upgrade/phase-15.1/PHASE_15_1_FINAL_REPORT.md`
- `docs/upgrade/phase-15.1/PHASE_15_1_PROGRESS.md`

### Tests
- `pytest`: 203 passed, 3 warnings.
- `ruff check src tests`: 0 errors.
- `mypy src`: 0 errors.

### Acceptance decision
PHASE 15.1 PASSED WITH LIMITATIONS (see final report).