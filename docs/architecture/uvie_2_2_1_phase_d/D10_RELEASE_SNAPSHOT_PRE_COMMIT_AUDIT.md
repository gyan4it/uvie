# UVIE 2.2.1 — Phase D10: Release Snapshot Pre-Commit Audit

## 1. Repository identity

- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`
- Working tree: modified tracked files plus untracked Phase D deliverables and release artifacts.

## 2. Git status

Tracked modifications:

- `docs/INSTALL.md`
- `docs/LIMITATIONS.md`
- `docs/MANIFEST.md`
- `docs/RELEASE_NOTES.md`
- `docs/TROUBLESHOOTING.md`
- `pyproject.toml`
- `src/uvie/__init__.py`
- `src/uvie/adapters/mcp/server.py`
- `src/uvie/adapters/models/ollama_adapter.py`
- `src/uvie/api/app.py`
- `src/uvie/application/default_dependencies.py`
- `src/uvie/cli.py`
- `src/uvie/domain/config.py`
- `src/uvie/observability/tracing.py`

Untracked deliverables:

- `docs/architecture/uvie_2_2_1_phase_d/`
- `requirements-dev.lock`
- `requirements.lock`
- `scripts/build_windows_portable.ps1`
- `scripts/doctor.ps1`
- `scripts/install_windows.ps1`
- `scripts/run_mcp.ps1`
- `scripts/run_rest.ps1`
- `scripts/uninstall_windows.ps1`
- `src/uvie/application/ollama_model_service.py`
- `src/uvie/application/runtime_diagnostics.py`
- `tests/integration/test_d6_1_installation_lifecycle.py`
- `tests/unit/test_application_lifecycle.py`
- `tests/unit/test_ollama_model_service.py`
- `tests/unit/test_runtime_diagnostics.py`
- `tests/unit/test_version_reporting.py`

No deleted files were identified.

## 3. File inventory

### Application source

- `src/uvie/` including all Phase A–C and D source changes.

### Application configuration

- `pyproject.toml`
- `config.yaml` if present
- `.env.example`

### Tests

- Existing Phase A–C tests.
- `tests/unit/test_ollama_model_service.py`
- `tests/unit/test_runtime_diagnostics.py`
- `tests/unit/test_application_lifecycle.py`
- `tests/unit/test_version_reporting.py`
- `tests/integration/test_d6_1_installation_lifecycle.py`

### Production dependency lock

- `requirements.lock`

### Development dependency lock

- `requirements-dev.lock`

### Installation and uninstallation scripts

- `scripts/build_windows_portable.ps1`
- `scripts/install_windows.ps1`
- `scripts/run_mcp.ps1`
- `scripts/run_rest.ps1`
- `scripts/doctor.ps1`
- `scripts/uninstall_windows.ps1`

### Architecture documentation

- `docs/architecture/uvie_2_2_1_phase_d/`

### Phase completion reports

- `docs/architecture/uvie_2_2_1_phase_d/` D1–D9 reports and closure documents.

### Security and acceptance reports

- D4, D5, D5.1, D5.1.1, D6, D6.1, D6.2, D7, D8 reports.

### Release manifest

- `docs/architecture/uvie_2_2_1_phase_d/UVIE_2_2_1_RELEASE_MANIFEST.md`

### Other required project files

- `README.md`, `docs/MANIFEST.md`, `docs/INSTALL.md`, `docs/LIMITATIONS.md`, `docs/RELEASE_NOTES.md`,
  `docs/TROUBLESHOOTING.md`, `docs/GIT_GOVERNANCE_AND_RELEASE.md`

## 4. Source integrity findings

- Package version: `2.2.1`
- Installed package version: `2.2.1`
- CLI version: `uvie 2.2.1`
- Quality gates:
  - `pytest -q` → 864 passed, 3 warnings
  - `ruff check src tests` → clean
  - `ruff format --check src tests` → 168 files already formatted
  - `mypy src` → no issues in 81 source files

## 5. Security findings

- No `.env`, secrets, credentials, or private data included.
- No unsafe archive paths in the portable distribution.
- No model weights or private data packaged.
- Path access remains restricted to configured roots.
- Temporary files remain private and bounded.

## 6. Version and manifest verification

- Product: UVIE
- Version: 2.2.1
- Python compatibility: 3.11, 3.12
- Package filename: `uvie-2.2.1-windows-portable.zip`
- Package size: 679,764 bytes
- SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- ZIP integrity: PASS
- Build source provenance: NOT FULLY VERIFIED
- Second-machine validation: NOT TESTED

## 7. Release artifact status

The existing portable ZIP is a **STALE CANDIDATE**. It was built before version reconciliation and
its embedded `pyproject.toml` still reports `0.1.0`.

It must be rebuilt from an authorized committed source snapshot.

## 8. Provenance limitations

- The artifact was built from the current uncommitted working tree.
- No commit or tag exists for the Phase D changes.
- The ZIP cannot be proven to correspond to a single committed source state.

## 9. Proposed commit file list

Include all modified tracked files and all untracked Phase D deliverables except generated runtime
artifacts and temporary test data.

Proposed inclusion:

- Modified tracked source, configuration and documentation files listed above.
- New application services and tests.
- New packaging scripts.
- New dependency lock files.
- New Phase D documentation and reports.

## 10. Proposed exclusions

Exclude:

- `.env`
- `.venv`, `venv`
- `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`
- `dist/`, `build/`
- `work/`, `tmp/`
- Generated media: `*.png`, `*.jpg`, `*.jpeg`, `*.webp`, `*.pdf`, `*.mp4`, `*.mov`, `*.avi`, `*.mkv`
- Model weights and private data
- Temporary test directories under `%TEMP%`

## 11. Proposed commit message

`release: prepare UVIE 2.2.1 release snapshot`

## 12. Proposed tag

`v2.2.1` (not created; requires explicit authorization)

## 13. Outstanding release conditions

1. Build source provenance is not fully verified.
2. The existing portable ZIP is a stale candidate.
3. Second-machine validation has not been performed.
4. `uvie --version` reports package metadata only.
5. Python, Ollama, Tesseract and FFmpeg remain external prerequisites.

## 14. Final recommendation

**APPROVED FOR COMMIT AUTHORIZATION**

The source tree is in a clean, verified, auditable state. The proposed commit list is complete and
excludes secrets, private data, and generated artifacts. The existing ZIP must be rebuilt and
re-verified after a committed release snapshot is established. No commit, tag, push, or deployment was
performed.