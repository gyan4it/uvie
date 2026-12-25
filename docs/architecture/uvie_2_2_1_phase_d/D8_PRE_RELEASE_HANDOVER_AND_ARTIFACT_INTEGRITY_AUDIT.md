# UVIE 2.2.1 — Phase D8: Pre-Release Handover and Artifact Integrity Audit

## 1. Executive summary

D8 is a read-only pre-release audit. No source code, tests, configuration, documentation, artifacts,
or Git state were modified.

The Windows portable distribution is structurally valid and internally consistent with the staged
directory. Its SHA-256 checksum is recorded below. However, build source provenance is not fully
verified because the artifact was built from the current uncommitted working tree rather than a clean
committed baseline. In addition, the package metadata version (`0.1.0`) does not match the release
target (`2.2.1`).

Final handover verdict: **APPROVED WITH CONDITIONS**.

## 2. Repository identity

- Repository: `C:\UVIE\uvie`
- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`
- Git status: modified tracked files plus untracked Phase D deliverables and release artifacts.

Tracked modifications:

- `pyproject.toml`
- `src/uvie/adapters/mcp/server.py`
- `src/uvie/adapters/models/ollama_adapter.py`
- `src/uvie/api/app.py`
- `src/uvie/application/default_dependencies.py`
- `src/uvie/cli.py`
- `src/uvie/domain/config.py`

Untracked deliverables include Phase D documentation, lock files, scripts, new application services,
and new tests. `.env` is ignored and was not included.

## 3. Git status and commit information

- HEAD and branch match the supplied baseline.
- `git diff --check` reported no whitespace errors.
- The working tree contains all Phase A–C and Phase D changes.
- No commit, tag, push, deployment, reset, clean, or stash was performed during D8.

## 4. Changed-file inventory

| Category | Files |
|----------|-------|
| Application source | `src/uvie/adapters/models/ollama_adapter.py`, `src/uvie/application/default_dependencies.py`, `src/uvie/application/ollama_model_service.py`, `src/uvie/application/runtime_diagnostics.py`, `src/uvie/cli.py`, `src/uvie/domain/config.py`, `src/uvie/adapters/mcp/server.py`, `src/uvie/api/app.py` |
| Configuration | `pyproject.toml` |
| Tests | `tests/unit/test_ollama_model_service.py`, `tests/unit/test_runtime_diagnostics.py`, `tests/unit/test_application_lifecycle.py`, `tests/integration/test_d6_1_installation_lifecycle.py` |
| Build scripts | `scripts/build_windows_portable.ps1`, `scripts/install_windows.ps1`, `scripts/run_mcp.ps1`, `scripts/run_rest.ps1`, `scripts/doctor.ps1`, `scripts/uninstall_windows.ps1` |
| Documentation | `docs/architecture/uvie_2_2_1_phase_d/*` |
| Lock files | `requirements.lock`, `requirements-dev.lock` |
| Release artifacts | `dist/uve-2.2.1-windows-portable.zip` and staged directory (ignored by `.gitignore`) |
| Unknown | None identified |

## 5. Release manifest verification

Verified claims:

- Product: UVIE
- Version: 2.2.1
- Release target: Windows portable distribution
- Branch: `feature/p15-security-release`
- Git commit: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`
- Build date: 2026-12-25
- Package filename: `uvie-2.2.1-windows-portable.zip`
- Package size: 679,764 bytes
- Staged directory size: 1,677,383 bytes
- Staged file count: 327
- Staged directory count: 65
- ZIP entry count: 332
- ZIP integrity: PASS
- Unsafe archive paths: none
- Python compatibility: 3.11, 3.12
- Verified Python: 3.12.10
- Test results: 859 passed, 3 warnings
- Ruff: clean
- Mypy: no issues in 81 source files
- Packaged install: PASS
- Packaged doctor: PASS
- Packaged REST health: PASS
- Packaged MCP startup: PASS
- Relocation: PASS

Inconsistent entries:

- `pyproject.toml` reports `version = "0.1.0"`, while the manifest reports `2.2.1`.
- `uvie --version` therefore reports `0.1.0`, not `2.2.1`.
- The manifest does not include the SHA-256 checksum. The checksum is recorded in this audit.

## 6. ZIP integrity results

- Exact path: `dist\uvie-2.2.1-windows-portable.zip`
- File size: 679,764 bytes
- SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- ZIP integrity: PASS (`testzip()` returned `None`)
- Entry count: 332
- Unsafe paths: none
- `.env` entries: none
- `.git` entries: none
- Development virtual environment entries: none
- Editable dependency entries: none
- Forbidden generated-media extensions: none

## 7. SHA-256 checksum

```
676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c
```

## 8. Directory and ZIP comparison

- Staged file count: 333
- ZIP file count: 333
- Missing in ZIP: none
- Extra in ZIP: none
- Payload match: PASS

## 9. Security inspection

- No `.env` file is present in the archive.
- No suspicious credential-bearing file names were found.
- Suspicious content matches were documentation references only; no secrets or credentials were found.
- No `.git` directory is present.
- No development virtual environment is present.
- No unsafe archive paths are present.
- No forbidden generated media files are present.
- REST defaults to loopback.
- Path access remains restricted to configured roots.

## 10. Build provenance assessment

`BUILD_SOURCE_PROVENANCE = NOT FULLY VERIFIED`

The ZIP was built from the current working tree, which contains uncommitted Phase A–C and Phase D
changes. The artifact includes the modified tracked files and untracked deliverables, so it cannot be
proven to correspond to a single committed source state. The manifest records the Phase C baseline
commit, but the build occurred after subsequent uncommitted work.

This is a provenance limitation, not evidence that the build is invalid.

## 11. Outstanding conditions

1. Commit or otherwise establish a source snapshot before claiming immutable release provenance.
2. Reconcile `pyproject.toml` version (`0.1.0`) with the release version (`2.2.1`) and package
   metadata (`VERSION.txt`).
3. Perform second-machine validation.
4. Validate the uninstall procedure on a real installed package.
5. Document or implement symlink and junction handling more explicitly.
6. Record the SHA-256 checksum in the release manifest.
7. Confirm that the package is built from a clean, committed source state.

## 12. Final handover verdict

**APPROVED WITH CONDITIONS**

The source state, release manifest and Windows portable distribution are sufficiently verified for an
authorized release handover, with documented limitations. The conditions are source provenance,
version metadata consistency, and external-machine validation.

## 13. Recommended next action

Do not deploy or publish. Establish a committed release snapshot, reconcile version metadata, and
perform second-machine validation before final release authorization.