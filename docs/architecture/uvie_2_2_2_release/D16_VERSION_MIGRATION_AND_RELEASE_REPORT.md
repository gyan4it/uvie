# UVIE 2.2.2 — Phase D16: Version Migration and Release Report

## Executive summary

UVIE has been migrated from version 2.2.1 to version 2.2.2. All source code, package metadata,
CLI reporting, FastAPI metadata, tracing metadata, tests, build scripts, and current-release
documentation have been updated consistently.

The previous UVIE 2.2.1 release tag and verified portable artifact remain completely unchanged.

All quality gates pass (864 tests, Ruff clean, Mypy clean). No commit, tag, push, deployment, or
rebuild was performed.

Final verdict: **APPROVED FOR 2.2.2 RELEASE SNAPSHOT**.

## Previous version

2.2.1

## New version

2.2.2

## Files modified

### Source code (6 files)

- `pyproject.toml`: version 2.2.1 → 2.2.2
- `src/uvie/__init__.py`: __version__ 2.2.1 → 2.2.2
- `src/uvie/observability/tracing.py`: subsystem_version 2.2.1 → 2.2.2
- `src/uvie/cli.py`: fallback version 2.2.1 → 2.2.2
- `src/uvie/application/provenance_capture.py`: subsystem_version 2.2.1 → 2.2.2
- `src/uvie/api/app.py`: FastAPI version 2.2.1 → 2.2.2

### Build scripts (1 file)

- `scripts/build_windows_portable.ps1`: Version default 2.2.1 → 2.2.2

### Tests (2 files)

- `tests/unit/test_version_reporting.py`: updated to 2.2.2
- `tests/unit/test_evidence_envelope.py`: updated version references to 2.2.2

### Current-release documentation (5 files)

- `docs/MANIFEST.md`: Version 2.2.1 → 2.2.2
- `docs/INSTALL.md`: Version 2.2.1 → 2.2.2
- `docs/LIMITATIONS.md`: Version 2.2.1 → 2.2.2
- `docs/TROUBLESHOOTING.md`: Version 2.2.1 → 2.2.2
- `docs/RELEASE_NOTES.md`: Version 2.2.1 → 2.2.2

### New documentation (3 files)

- `docs/architecture/uvie_2_2_2_release/UVIE_2_2_2_RELEASE_MANIFEST.md`
- `docs/architecture/uvie_2_2_2_release/D16_VERSION_MIGRATION_AND_RELEASE_PREPARATION.md`
- `docs/architecture/uvie_2_2_2_release/D16_VERSION_MIGRATION_AND_RELEASE_REPORT.md`

## Historical files preserved

The following historical files were NOT modified:

- `src/uvie/application/runtime_diagnostics.py` (docstring retains 2.2.1 reference)
- All files under `docs/architecture/uvie_2_2_1_phase_d/`
- All files under `reports/uvie_2_2_1/`
- All files under `docs/upgrade/pack_22_1/`
- `00_Governance_22_1/`
- `UVIE_2_2_1_TRACKER.md`, `UVIE_2_2_1_EXECUTION_LOG.md`
- `docs/PHASE_A_IMPLEMENTATION_REPORT.md`, `docs/PHASE_A_CORRECTION_REPORT.md`

## Package metadata verification

- `python -m pip show uvie` → `Version: 2.2.2`
- `uvie.__version__` → `2.2.2`

## CLI verification

- `uvie --version` → `uvie 2.2.2`

## Application version verification

- FastAPI application version: `2.2.2` (source code verified)
- Tracing subsystem version: `2.2.2` (source code verified)

## Test results

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files

## Dependency review

- `requirements.lock`: unchanged
- `requirements-dev.lock`: unchanged
- No dependency versions modified
- Python compatibility: 3.11, 3.12 (unchanged)
- `pip check`: no broken requirements

## Old artifact checksum verification

- Path: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Size: 712,123 bytes
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Status: UNCHANGED (verified before and after D16)

## Remaining release conditions

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.
- New 2.2.2 artifact has not been built.

## Proposed future commit

- Proposed commit message: `release: prepare UVIE 2.2.2 release snapshot`
- Proposed tag: `v2.2.2` (NOT CREATED)
- Requires explicit authorization.

## Proposed future tag

- Tag name: `v2.2.2`
- Target commit: PENDING (will be the D16 commit SHA)
- Status: NOT CREATED

## Final verdict

**APPROVED FOR 2.2.2 RELEASE SNAPSHOT**

The version migration is complete and consistent. All quality gates pass. The previous 2.2.1 release
is preserved. No commit, tag, push, deployment, or rebuild was performed. Waiting for explicit
authorization.