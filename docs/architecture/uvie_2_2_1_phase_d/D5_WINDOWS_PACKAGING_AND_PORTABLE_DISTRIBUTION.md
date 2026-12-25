# UVIE 2.2.1 — Phase D5: Windows Packaging and Portable Distribution

## 1. Purpose

Phase D5 defines and implements a reproducible Windows packaging workflow for UVIE 2.2.1.
It does not bundle model weights, Ollama, Tesseract, FFmpeg, `.env`, private data, or development caches.

## 2. Packaging technology decision

No bundler (PyInstaller, cx_Freeze, Nuitka) is currently installed and none is required.
UVIE uses a portable source-and-virtual-environment distribution:

- Application payload: `app/` containing source, configuration templates, documentation, lock file and project metadata.
- Runtime: a local `.venv` created by `scripts/install_windows.ps1`.
- Entry points: console scripts provided by the installed package.

Rationale:

- Avoids large native binary bundles.
- Preserves Python package semantics and editable development workflow.
- Keeps OpenCV, PyMuPDF, Pillow and Tesseract boundaries explicit.
- Allows users to inspect and update dependencies through `requirements.lock`.
- Avoids bundling model weights or private data.

## 3. Distribution directory structure

```
uvie-2.2.1-windows-portable/
  app/
    src/uvie/
    docs/
    config.yaml
    .env.example
    requirements.lock
    pyproject.toml
  scripts/
    install_windows.ps1
    run_mcp.ps1
    run_rest.ps1
    doctor.ps1
  VERSION.txt
  README-PORTABLE.txt
```

## 4. Build procedure

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1
```

The script:

1. Creates a clean staging directory.
2. Copies the application payload.
3. Removes generated artifacts and private/generated media.
4. Copies runtime scripts.
5. Writes version and portable README files.
6. Creates a zip archive.

## 5. Runtime prerequisites

- Windows 11.
- Python 3.11 or 3.12.
- Ollama (optional, for VLM inference).
- Tesseract-OCR (optional, for OCR).
- FFmpeg/ffprobe (optional, for external video tooling).

## 6. Configuration and data locations

- Application payload: `app/`
- Virtual environment: `runtime/.venv`
- User configuration: `app/.env`
- Logs: application/runtime logs under the user profile or configured log location
- Temporary files: OS temporary directory under `uvie_temp` / `uvie_pdf_pages`

No hardcoded development-machine paths are used by the portable scripts.

## 7. Security exclusions

The build excludes:

- `.env`
- `.venv`, `venv`
- `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`
- `.git`
- `dist`, `build`, `work`, `tmp`
- Generated media: `*.png`, `*.jpg`, `*.jpeg`, `*.webp`, `*.pdf`, `*.mp4`, `*.mov`, `*.avi`, `*.mkv`
- Model weights and private data

## 8. Package size

Package size was not measured in this phase because the build was not run under the current
memory-caution condition. The build procedure is provided for execution in a suitable environment.

## 9. Smoke-test evidence

No packaged application smoke test was run in this phase. The implementation is verified by the
existing source-level test suite and quality gates.

## 10. Known limitations

- Python is not bundled; it remains a prerequisite.
- Ollama, Tesseract and FFmpeg are external prerequisites.
- No installer executable is provided.
- Package size has not been measured.
- External-machine validation has not been performed.
- No live model-quality benchmark is included.

## 11. Stop condition

Phase D5 is complete. No deployment, publishing, or next phase was started.
