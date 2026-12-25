# UVIE 2.2.1 — Phase D5.1.1: Portable Build Verification Report

## 1. Pre-build verification

Verified before build:

- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- `requirements.lock` and `requirements-dev.lock` contain no editable external or self-referential UVIE dependencies.
- All five packaging scripts exist.
- D5.1.1 report was present before this update.

## 2. Memory safety gate

Checked immediately before build:

- Free RAM: 1996 MB / 7884 MB
- Used RAM: 74.7%
- CPU load: 17%
- Verdict: OK for one heavy job at a time.

The 1 GB minimum was met.

## 3. Build execution

Exact command:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1
```

Result:

- Exit code: 0
- Build duration: 3.958 seconds
- Portable output directory: `dist\uvie-2.2.1-windows-portable`
- ZIP archive location: `dist\uvie-2.2.1-windows-portable.zip`
- Directory size: 1,677,383 bytes
- ZIP size: 679,764 bytes
- File count: 327
- Directory count: 65

## 4. Distribution inspection

Verified in the actual generated directory and ZIP archive:

- Required application files present.
- Runtime scripts present.
- Configuration templates present.
- Runtime and development lock files present.
- Version metadata present.
- Portable README present.
- No `.env`.
- No `.git`.
- No development virtual environment.
- No editable external or self-referential dependency entries.
- No forbidden generated media extensions.
- ZIP integrity: `testzip()` returned `None`.
- ZIP entry count: 332.
- No unsafe archive paths.
- Only `.env.example` contains `.env` in its filename.

## 5. Packaged application smoke tests

A fresh package-local virtual environment was installed successfully in a copied portable package.

Verified:

1. Python version detection: Python 3.12.10.
2. Installation: completed successfully; `pip check` reported no broken requirements.
3. CLI startup and doctor: `uvie doctor --json` exited 0.
4. REST startup and shutdown: `http://127.0.0.1:8765/v1/health` returned HTTP 200 with `{"status":"healthy","service":"uvie"}`.
5. MCP startup and shutdown: process started and exited cleanly with code 0.
6. Configuration loading: `config: ok`.
7. Ollama detection: reported `not_configured` without downloading a model.
8. Temporary and log directory behavior: no source-repository writes were observed.

`uvie --version` is not supported by the current CLI and was not tested.

## 6. Relocation test

The portable directory was copied to a separate temporary location and installed there successfully.

- Installation exit code: 0
- Doctor exit code: 0
- Doctor reported the same healthy status.
- Relative path resolution worked after relocation.

No unrelated directory was overwritten or deleted.

## 7. Failures and limitations

- `uvie --version` is not implemented and was not tested.
- The package is not fully self-contained: Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- No installer executable is provided.
- External-machine validation beyond the current Windows 11 host has not been performed.
- No live model-quality benchmark was run.

## 8. Final verdict

**APPROVED WITH CONDITIONS**

The portable distribution now builds successfully, passes archive inspection, installs into a fresh
package-local virtual environment, passes CLI and REST smoke tests, and passes a relocation test.
Remaining conditions are external-machine validation, package size reporting, and optional
installer/version-command improvements.