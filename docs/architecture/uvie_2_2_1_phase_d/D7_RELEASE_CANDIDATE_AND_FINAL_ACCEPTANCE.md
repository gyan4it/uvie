# UVIE 2.2.1 — Phase D7: Release Candidate and Final Acceptance

## 1. Product identity and release target

- Product: Universal Vision Intelligence Engine (UVIE)
- Version: 2.2.1
- Release target: Windows portable distribution
- Branch: `feature/p15-security-release`
- Baseline commit: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`

## 2. System architecture summary

UVIE is a local-first application. MCP and REST share one canonical orchestrator and one shared
service graph. PDF analysis is an application service. Provenance, validation, fusion, typed
relationships and conflict detection are integrated. Ollama is optional and local.

## 3. Installation requirements

- Windows 11.
- Python 3.11 or 3.12.
- Approximately 2 GB disk space for the virtual environment and dependencies.
- At least 1 GB free RAM for normal operation; 1.5 GB preferred.

## 4. Supported Python version

- Python 3.11 or 3.12.
- Verified on Python 3.12.10.

## 5. External prerequisites

- Ollama, optional, for VLM inference.
- Tesseract-OCR, optional, for OCR.
- FFmpeg/ffprobe, optional, for external video tooling.

## 6. Ollama configuration

- Base URL defaults to `http://127.0.0.1:11434`.
- Model ID defaults to `CONFIGURE_AFTER_BENCHMARK`.
- Connection timeout defaults to 10 seconds.
- Request timeout defaults to 180 seconds.
- Vision capability defaults to `unknown`.
- No model is downloaded automatically.

## 7. Model configuration

- Configure `models.ollama.model_id` after benchmark and licence review.
- Live validation succeeded with `qwen2.5vl:3b`.
- `/api/show` reported `capabilities: ["completion", "vision"]`.
- Minimal vision inference completed with summary `The image is a solid red color.` in 66026 ms.

## 8. Installation instructions

1. Extract the portable ZIP.
2. Run `scripts\install_windows.ps1`.
3. Run `scripts\doctor.ps1`.
4. Run `scripts\run_rest.ps1` or `scripts\run_mcp.ps1`.

## 9. Startup instructions

- MCP: `scripts\run_mcp.ps1`
- REST: `scripts\run_rest.ps1`
- Diagnostics: `scripts\doctor.ps1`

## 10. REST and MCP usage

- REST health endpoint: `http://127.0.0.1:8765/v1/health`
- MCP runs over stdio.
- Both transports use the shared application service graph.

## 11. Diagnostics instructions

Run:

```powershell
uvie doctor --json
```

Diagnostics include Python version, configuration, roots, Tesseract, Ollama, memory and temporary storage.

## 12. Backup and recovery instructions

- Back up the `app/` directory before replacement.
- Restore from backup if upgrade fails.
- User data and logs are preserved by default.
- Use `scripts\uninstall_windows.ps1 -DryRun` before destructive operations.

## 13. Uninstallation instructions

Run:

```powershell
scripts\uninstall_windows.ps1
```

User data is preserved by default. Use `-RemoveUserData` only with explicit confirmation.

## 14. Security considerations

- No secrets are packaged.
- `.env` is excluded.
- REST defaults to loopback.
- Path access is restricted to configured roots.
- Temporary files are private and cleaned.
- No arbitrary shell execution from tool arguments.

## 15. Resource requirements and limitations

- CPU-only operation.
- 8 GB RAM baseline.
- Python 3.11 or 3.12.
- Optional Ollama model may require several GB of RAM.
- In-flight HTTP cancellation is not supported.

## 16. Known issues

- No installer executable.
- `uvie --version` reports package metadata only.
- No automatic upgrade or rollback.
- No second-machine validation.
- No persistent provenance store.

## 17. Troubleshooting

- Low RAM: free memory or reduce workload.
- Missing model: configure `models.ollama.model_id` and pull the model.
- Ollama unreachable: start Ollama.
- Invalid configuration: correct `config.yaml` or environment variables.
- Temporary files: check disk space and permissions.

## 18. Independent validation checklist

1. Extract the portable ZIP.
2. Run `scripts\install_windows.ps1`.
3. Run `scripts\doctor.ps1`.
4. Run `scripts\run_rest.ps1` and check `/v1/health`.
5. Run `scripts\run_mcp.ps1`.
6. Verify Ollama detection.
7. Verify configuration persistence.
8. Copy the package to another directory and repeat doctor.
9. Run `scripts\uninstall_windows.ps1 -DryRun`.
10. Confirm user data is preserved.