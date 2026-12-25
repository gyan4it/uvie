# UVIE 2.2.1 — Phase D6: Installation, Upgrade and Recovery Validation

## 1. Purpose

Phase D6 validates the complete installation lifecycle of the D5 portable distribution on Windows 11.
It is a validation phase; no application source code was changed.

## 2. Installation procedure

1. Extract the portable directory.
2. Run `scripts\install_windows.ps1`.
3. Run `scripts\doctor.ps1`.
4. Run `scripts\run_rest.ps1` or `scripts\run_mcp.ps1`.

Installation creates a package-local virtual environment under `runtime/.venv`.

## 3. Directory structure

- `app/`: application payload, configuration templates, lock files.
- `runtime/.venv/`: package-local Python environment.
- `user-data/`: user-owned test data (test-created).
- `logs/`: user-owned logs (test-created).
- OS temporary directory: temporary processing files.

## 4. Configuration persistence

- User-managed `.env` is not overwritten by the installation script.
- A simulated upgrade preserved `.env`, user data and logs.
- Configuration validation failures are reported by `uvie doctor`.

## 5. User data preservation

- User data and logs remain outside the replaced application directory.
- Application updates replace only the `app/` payload.
- Backup of the previous application directory is created before replacement.

## 6. Upgrade procedure

Manual upgrade procedure validated:

1. Back up the existing `app/` directory.
2. Replace `app/` with the new application payload.
3. Restore user-managed `.env`.
4. Retain `runtime/`, `user-data/`, and `logs/`.
5. Run `uvie doctor`.
6. Run REST or MCP smoke tests.

## 7. Backup strategy

- A complete backup of the application directory is created before replacement.
- Backup location is recorded by the operator.
- Restoration is performed by replacing the broken application directory with the backup.

## 8. Recovery and rollback

- Rollback was tested by replacing `app/` with a broken application and restoring from backup.
- After restoration, `uvie doctor --json` exited 0.
- The restored application lacked the simulated upgrade marker, confirming restoration to the
  pre-upgrade state.

## 9. Uninstallation status

No uninstaller is implemented. Uninstallation is manual:

- Remove the portable directory.
- Preserve or delete `user-data/` and `logs/` according to user choice.
- External Ollama, Tesseract and FFmpeg installations are not removed.

## 10. Test scenarios and evidence

Fresh installation:

- Install exit code: 0.
- Duration: 48.668 seconds.
- `pip check`: no broken requirements.
- `uvie doctor --json`: exit 0.
- REST health: HTTP 200.
- MCP startup: process exited cleanly with code 0.

Configuration and data preservation:

- Custom `.env` values preserved across simulated upgrade.
- User data and logs preserved.

Upgrade:

- Simulated upgrade using a modified package payload.
- Application marker changed.
- User configuration, data and logs preserved.

Failure handling:

- Invalid configuration reported with exit code 1.
- Missing Ollama server reported as `not_running` without fatal application failure.
- Broken application restored successfully from backup.

Relocation:

- Package copied to a separate temporary directory.
- Installation and doctor succeeded after relocation.

## 11. Known limitations

- No uninstaller is implemented.
- No automatic upgrade or rollback mechanism is implemented.
- `uvie --version` is not supported.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- No external-machine validation was performed.

## 12. Stop condition

Phase D6 is complete. No deployment, publishing or next phase was started.