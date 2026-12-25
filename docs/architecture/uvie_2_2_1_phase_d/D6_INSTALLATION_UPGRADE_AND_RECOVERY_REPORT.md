# UVIE 2.2.1 — Phase D6: Installation, Upgrade and Recovery Report

## 1. Fresh installation evidence

- Package: `dist\uvie-2.2.1-windows-portable`
- Installation exit code: 0
- Duration: 48.668 seconds
- `pip check`: no broken requirements
- `uvie doctor --json`: exit 0
- REST health: HTTP 200
- MCP startup/shutdown: clean exit code 0

## 2. Configuration and data preservation evidence

- Custom `.env` values were preserved across a simulated upgrade.
- User data and logs were preserved.

## 3. Upgrade evidence

- A controlled simulated upgrade replaced the application payload.
- The upgraded application marker was present.
- User configuration, data and logs were preserved.

## 4. Failure-handling evidence

- Invalid configuration produced exit code 1.
- Missing Ollama server was reported as `not_running` without fatal application failure.
- A broken application was restored successfully from backup.

## 5. Recovery and rollback evidence

- Backup of the application directory was created before replacement.
- Restoration returned the application to the pre-upgrade state.
- `uvie doctor --json` exited 0 after restoration.

## 6. Uninstallation status

No uninstaller is implemented. Uninstallation is manual and must preserve or delete user data
according to user choice.

## 7. Automated test results

No new automated tests were added in Phase D6. Existing source-level quality gates remain green:

- `pytest -q` → 838 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 163 files already formatted
- `mypy src` → no issues in 81 source files

## 8. Remaining limitations

- No uninstaller.
- No automatic upgrade or rollback mechanism.
- `uvie --version` is not supported.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- No external-machine validation was performed.

## 9. Exact prerequisites before D7

- Implement or document an uninstall procedure.
- Add automated installation-lifecycle tests if required.
- Validate on a second Windows 11 machine.
- Decide whether `uvie --version` should be added.

## 10. Final verdict

**APPROVED WITH CONDITIONS**

Phase D6 validates the installation, upgrade, failure-handling, and recovery lifecycle using the actual
portable distribution. Remaining conditions are external-machine validation, uninstallation support,
and optional version-command support.