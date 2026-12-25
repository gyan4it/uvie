# UVIE 2.2.1 — Phase D6.2: Uninstaller Security Hardening and Lifecycle Validation

## 1. Purpose

Phase D6.2 closes the D6.1 acceptance conditions by hardening the manual uninstaller and adding
automated lifecycle tests.

## 2. Path validation strategy

- Installation and data roots are resolved with `[System.IO.Path]::GetFullPath`.
- Protected roots cannot be selected directly.
- Reparse points and linked directories are detected before destructive operations.
- Dry-run performs no deletion.
- User data is preserved by default.
- External dependencies are never removed.

## 3. Symlink and junction handling

- `Get-Item` checks the `ReparsePoint` attribute.
- If an application or data path is a reparse point, uninstallation is rejected.
- Dry-run and normal mode use the same validation.

## 4. Backup and recovery procedure

- `-Backup` creates a ZIP archive of the application payload.
- `.env` is excluded unless `-IncludeEnvInBackup` is supplied.
- User data is excluded unless `-IncludeUserDataInBackup` is supplied.
- Backup archive integrity is verified with `System.IO.Compression.ZipFile`.
- Unsafe archive paths are rejected.
- If backup creation fails, uninstallation aborts before deletion.
- An existing backup is not overwritten without `-Force` or `-OverwriteBackup`.

## 5. User-data preservation policy

- User data and logs are preserved by default.
- `-RemoveUserData` is required for deletion.
- Explicit confirmation is required unless `-Force` is supplied.
- Dry-run identifies exactly what would be removed.

## 6. Destructive-operation safeguards

- Application deletion is limited to fixed application paths.
- Protected roots are rejected.
- Reparse points are rejected.
- Explicit confirmation is required.
- Process detection is advisory and aborts by default when processes are found.
- No external Ollama, Tesseract or FFmpeg installation is removed.

## 7. Automated test coverage

`tests/integration/test_d6_1_installation_lifecycle.py` now contains 12 tests covering:

- CLI version output.
- Uninstall dry-run preservation.
- Unsafe-root rejection.
- Backup creation and integrity.
- Backup failure preventing deletion.
- Explicit confirmation.
- Unicode paths.
- Junction rejection.
- Path traversal rejection.
- Explicit user-data deletion.
- Process detection.
- Reinstallation and recovery.

## 8. Real portable-package test evidence

The D6 portable package was previously installed, upgraded, and restored successfully. The D6.2
changes were validated through isolated temporary-directory tests.

## 9. Second-machine validation status

Not performed. The D6 checklist remains available for a second Windows 11 machine.

## 10. Security considerations

- No broad recursive deletion based on unchecked input.
- Protected roots are rejected.
- Reparse points are rejected.
- Explicit confirmation is required.
- User data is preserved by default.
- External dependencies are never removed.
- `.env` is preserved or explicitly included in backup.

## 11. Actual validation evidence

- `pytest -q` → 859 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 167 files already formatted
- `mypy src` → no issues in 81 source files

## 12. Remaining limitations

- No automated second-machine validation.
- No automatic upgrade or rollback mechanism.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Symlink handling rejects linked paths rather than resolving them.

## 13. Stop condition

Phase D6.2 is complete. No deployment, publishing or next phase was started.