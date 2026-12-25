# UVIE 2.2.1 — Phase D6.1: Installation Lifecycle Hardening Report

## 1. Pre-implementation findings

- No safe manual uninstallation procedure existed.
- No `uvie --version` command existed.
- No automated installation-lifecycle tests existed.
- Second-machine validation had not been performed.

## 2. Uninstallation implementation and safety results

- Added `scripts/uninstall_windows.ps1`.
- Dry-run preserves all files.
- Unsafe roots are rejected.
- User data is preserved by default.
- External dependencies are never removed.

## 3. Automated lifecycle test coverage

- `tests/integration/test_d6_1_installation_lifecycle.py`
- 12 tests covering version output, dry-run preservation, unsafe-root rejection, backup
  creation, backup integrity, backup failure, explicit confirmation, Unicode paths, junction
  rejection, path traversal, explicit user-data deletion, process detection, and
  reinstallation/recovery.

## 4. CLI version implementation

- Added `--version` using `importlib.metadata.version("uvie")`.
- The command does not load application services.
- Normal version output passed.

## 5. Second-machine validation status

Not performed. A checklist is provided in the D6.1 document.

## 6. Security and data-preservation results

- No broad recursive deletion based on unchecked input.
- Protected roots are rejected.
- Explicit confirmation is required.
- User data is preserved by default.

## 7. Full quality-gate results

- `pytest -q` → 852 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 166 files already formatted
- `mypy src` → no issues in 81 source files

## 8. Files created and modified

Created:

- `scripts/uninstall_windows.ps1`
- `tests/integration/test_d6_1_installation_lifecycle.py`
- `docs/architecture/uvie_2_2_1_phase_d/D6_1_INSTALLATION_LIFECYCLE_HARDENING.md`
- `docs/architecture/uvie_2_2_1_phase_d/D6_1_INSTALLATION_LIFECYCLE_HARDENING_REPORT.md`

Modified:

- `src/uvie/cli.py`

## 9. Remaining limitations

- No uninstaller beyond the documented manual procedure.
- No automatic upgrade or rollback mechanism.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Second-machine validation has not been performed.

## 10. Final verdict

**APPROVED WITH CONDITIONS**

Phase D6.1 adds safe manual uninstallation, CLI version support, and automated lifecycle tests.
Second-machine validation remains a documented condition.