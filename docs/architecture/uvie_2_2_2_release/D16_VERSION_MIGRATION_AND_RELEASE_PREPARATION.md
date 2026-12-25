# UVIE 2.2.2 — Phase D16: Version Migration and Release Preparation

## 1. Purpose

Phase D16 migrates the current UVIE release candidate from version 2.2.1 to version 2.2.2.

The previous UVIE 2.2.1 release, its annotated Git tag, and its verified portable artifact are
preserved unchanged.

## 2. Repository and release history audit

- Branch: `feature/p15-security-release`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Existing `v2.2.1` tag: preserved, not modified
- Existing `v2.2.1` tag target: `355b2dce3304e502f9c67bc4c02d820054127a53`
- Uncommitted documentation and audit reports: preserved
- No files were discarded, reset, cleaned, or stashed.

## 3. Version source migration

The following files were updated from `2.2.1` to `2.2.2`:

### Source code

- `pyproject.toml`: `version = "2.2.2"`
- `src/uvie/__init__.py`: `__version__ = "2.2.2"`
- `src/uvie/observability/tracing.py`: `subsystem_version: str = "2.2.2"`
- `src/uvie/cli.py`: `return "2.2.2"`
- `src/uvie/application/provenance_capture.py`: `subsystem_version="2.2.2"`
- `src/uvie/api/app.py`: `version="2.2.2"`

### Build scripts

- `scripts/build_windows_portable.ps1`: `Version = "2.2.2"`

### Tests

- `tests/unit/test_version_reporting.py`: updated to 2.2.2
- `tests/unit/test_evidence_envelope.py`: updated version references to 2.2.2

### Current-release documentation

- `docs/MANIFEST.md`: `Version: 2.2.2`
- `docs/INSTALL.md`: `Version: 2.2.2`
- `docs/LIMITATIONS.md`: `Version: 2.2.2`
- `docs/TROUBLESHOOTING.md`: `Version: 2.2.2`
- `docs/RELEASE_NOTES.md`: `Version: 2.2.2 (pre-release baseline)`

### Historical files preserved (NOT modified)

- `src/uvie/application/runtime_diagnostics.py` (docstring retains 2.2.1 reference)
- All files under `docs/architecture/uvie_2_2_1_phase_d/`
- All files under `reports/uvie_2_2_1/`
- All files under `docs/upgrade/pack_22_1/`
- `00_Governance_22_1/`
- `UVIE_2_2_1_TRACKER.md`, `UVIE_2_2_1_EXECUTION_LOG.md`
- `docs/PHASE_A_IMPLEMENTATION_REPORT.md`, `docs/PHASE_A_CORRECTION_REPORT.md`

## 4. Historical release preservation

- Existing `v2.2.1` annotated Git tag: preserved, not modified.
- Existing tag target: `355b2dce3304e502f9c67bc4c02d820054127a53`: preserved.
- Existing remote tag: preserved.
- Existing 2.2.1 portable ZIP: preserved at `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Existing 2.2.1 SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Verified before and after D16: unchanged.

## 5. Test migration

Updated tests to verify:
- `pyproject.toml` version is 2.2.2.
- Package metadata reports 2.2.2.
- CLI reports 2.2.2.
- `uvie.__version__` reports 2.2.2.
- Version remains correct after clean installation.
- Evidence envelope version references updated to 2.2.2.

## 6. Dependency and compatibility review

- `requirements.lock`: unchanged.
- `requirements-dev.lock`: unchanged.
- `pyproject.toml`: only version field changed.
- No dependency versions were modified.
- Python compatibility: 3.11, 3.12 (unchanged).
- `pip check`: no broken requirements.

## 7. Release documentation

New documentation set created under `docs/architecture/uvie_2_2_2_release/`:
- `UVIE_2_2_2_RELEASE_MANIFEST.md`
- `D16_VERSION_MIGRATION_AND_RELEASE_PREPARATION.md`
- `D16_VERSION_MIGRATION_AND_RELEASE_REPORT.md`

## 8. Quality gates

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files
- `python -m pip show uvie` → `Version: 2.2.2`
- `uvie --version` → `uvie 2.2.2`
- `uvie.__version__` → `2.2.2`

## 9. Release artifact status

- BUILD_STATUS = NOT BUILT
- BUILD_SOURCE_COMMIT = PENDING AUTHORIZED COMMIT
- No new 2.2.2 portable ZIP has been created.
- The previous 2.2.1 ZIP remains the only verified artifact.

## 10. Known limitations

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.
- New 2.2.2 artifact has not been built.

## 11. Final verdict

**APPROVED FOR 2.2.2 RELEASE SNAPSHOT**

The version migration is complete and consistent. All quality gates pass. The previous 2.2.1 release
is preserved. No commit, tag, push, deployment, or rebuild was performed. Waiting for explicit
authorization for the next phase.