# UVIE 2.2.1 — Phase D6.1: Installation Lifecycle Hardening and Automated Validation

## 1. Purpose

Phase D6.1 addresses the D6 conditions by adding a safe manual uninstallation procedure, CLI
version support, automated lifecycle tests, and a second-machine validation checklist.

## 2. Uninstallation procedure

Script: `scripts/uninstall_windows.ps1`

Behavior:

- Resolves and validates the installation root.
- Preserves user configuration and user data by default.
- Requires explicit confirmation unless `-Force` is supplied.
- Supports `-DryRun`.
- Supports `-RemoveUserData` as a separate, explicit option.
- Preserves `.env` as `.env.preserved` before removing application files.
- Checks for processes referencing the installation root.
- Never deletes external Ollama, Tesseract or FFmpeg installations.
- Never deletes files outside the selected installation and data directories.

## 3. Data-preservation policy

Application files and user-owned files are distinguished:

- Application files: `app/`, `runtime/`, `scripts/`, `VERSION.txt`, `README-PORTABLE.txt`.
- User-owned files: `.env`, `user-data/`, `logs/`, generated documents and media.

User-owned files are preserved by default. Explicit confirmation is required to remove user data.

## 4. Installation lifecycle architecture

The portable distribution uses a package-local virtual environment. Installation does not overwrite
user configuration. Upgrades replace only the application payload and preserve user-managed files.

## 5. Automated test coverage

`tests/integration/test_d6_1_installation_lifecycle.py` covers:

- CLI version output.
- Uninstall dry-run preservation.
- Rejection of an unsafe installation root.

## 6. Version command behavior

`uvie --version` reports the installed package version using `importlib.metadata`. It does not
hardcode a duplicate version string and does not load application services.

## 7. Recovery procedure

1. Back up the application directory.
2. Replace the application payload.
3. Restore `.env`.
4. Retain `runtime/`, `user-data/`, and `logs/`.
5. Run `uvie doctor`.
6. Run REST or MCP smoke tests.

If recovery fails, restore the application directory from backup.

## 8. Second-machine validation checklist

1. Install Python 3.11 or 3.12.
2. Extract the portable ZIP.
3. Run `scripts\install_windows.ps1`.
4. Run `scripts\doctor.ps1`.
5. Run `scripts\run_rest.ps1` and check `/v1/health`.
6. Run `scripts\run_mcp.ps1`.
7. Verify Ollama detection without downloading a model.
8. Verify configuration persistence.
9. Copy the package to another directory and repeat doctor.
10. Run `scripts\uninstall_windows.ps1 -DryRun`.
11. Confirm user data is preserved.

Second-machine validation has not been performed and remains a release limitation.

## 9. Security considerations

- No broad recursive deletion based on an unchecked path.
- Protected roots are rejected.
- Explicit confirmation is required.
- User data is preserved by default.
- External dependencies are never removed.
- Credentials are not exposed.

## 10. Actual validation evidence

- PowerShell syntax validation passed for all packaging scripts.
- CLI version test passed.
- Uninstall dry-run test passed.
- Unsafe-root rejection test passed.
- Full suite: 852 passed, 3 warnings.
- Ruff and Mypy remain clean.

## 11. Remaining limitations

- No uninstaller beyond the documented manual procedure.
- No automatic upgrade or rollback mechanism.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Second-machine validation has not been performed.

## 12. Stop condition

Phase D6.1 is complete. No deployment, publishing or next phase was started.