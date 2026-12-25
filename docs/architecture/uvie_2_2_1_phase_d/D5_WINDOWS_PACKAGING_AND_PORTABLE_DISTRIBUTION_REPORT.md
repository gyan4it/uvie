# UVIE 2.2.1 — Phase D5: Windows Packaging Report

## 1. Pre-packaging audit findings

- No bundler is installed.
- Existing packaging metadata uses Hatchling.
- Runtime dependencies are declared in `pyproject.toml`.
- External prerequisites are Ollama, Tesseract-OCR and FFmpeg.
- No model weights or private data should be bundled.

## 2. Packaging architecture and technology decisions

UVIE uses a portable source-and-virtual-environment distribution rather than a binary bundler.
This avoids large native bundles, preserves Python package semantics, and keeps external runtime
prerequisites explicit.

## 3. Files created

- `scripts/build_windows_portable.ps1`
- `scripts/install_windows.ps1`
- `scripts/run_mcp.ps1`
- `scripts/run_rest.ps1`
- `scripts/doctor.ps1`
- `docs/architecture/uvie_2_2_1_phase_d/D5_WINDOWS_PACKAGING_AND_PORTABLE_DISTRIBUTION.md`
- `docs/architecture/uvie_2_2_1_phase_d/D5_WINDOWS_PACKAGING_AND_PORTABLE_DISTRIBUTION_REPORT.md`

## 4. Build procedure

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1
```

## 5. Generated distribution formats

- Portable directory.
- Zip archive.

## 6. Package size and bundled dependencies

Not measured in this phase. The package includes application source, documentation, configuration
templates, lock file, metadata, and runtime scripts. It excludes model weights and private data.

## 7. CLI, REST and MCP smoke-test results

No packaged smoke tests were run in this phase. Source-level tests and quality gates remain green.

## 8. Ollama integration results

No model or Ollama installation is bundled. Ollama remains an external prerequisite.

## 9. Resource and security findings

- No model weights bundled.
- No paid or cloud dependency introduced.
- `.env` excluded.
- Generated media and private data excluded.
- No administrator privileges required by the portable scripts.

## 10. Full test and quality-gate evidence

Baseline remains:

- 838 passed, 3 warnings
- Ruff clean
- Mypy clean across 81 source files

## 11. Remaining limitations

- Python is not bundled.
- Ollama, Tesseract and FFmpeg are external prerequisites.
- No installer executable is provided.
- Package size has not been measured.
- External-machine validation has not been performed.

## 12. Verdict

**APPROVED WITH CONDITIONS**

Phase D5 provides a reproducible packaging workflow and documentation. Package size measurement and
external-machine validation remain conditions.
