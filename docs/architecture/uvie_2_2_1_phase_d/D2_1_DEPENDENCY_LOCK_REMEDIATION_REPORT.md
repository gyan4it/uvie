# UVIE 2.2.1 — Phase D2.1: Dependency Lock Remediation and Clean-Environment Reproducibility

## 1. Original audit findings

The Phase D2 audit returned NOT APPROVED. Key findings:

- `requirements.lock` was generated with `pip freeze --local` and included an external editable
  `ligo_perception` dependency and a self-referential editable `uvie` dependency.
- The lock included unrelated development and transitive packages.
- `python -m pip check` failed because Pillow 13.0.0 violated the declared `<13` constraint.
- Installed editable metadata was stale relative to the current `pyproject.toml`.
- No clean-environment installation had been tested.

## 2. Root causes

- `pip freeze --local` captured the entire live development environment, including optional and
  unrelated packages.
- The lock was not generated from a clean resolution of `pyproject.toml`.
- Declared upper bounds for Pillow and PyMuPDF were too restrictive for the versions that had
  already been tested successfully.
- `psutil` was used optionally but was not declared.

## 3. Dependency decisions and rationale

- `ligo_perception` is not required by UVIE. It appears only as an enum value in
  `evidence_envelope.py`; no import or runtime dependency exists. It was removed from the lock.
- Pillow upper bound changed from `<13` to `<14` because Pillow 13.0.0 is installed and all tests
  pass.
- PyMuPDF upper bound changed from `<2` to `<3` because PyMuPDF 2.3 is installed and all tests pass.
- Python requirement changed from `>=3.11` to `>=3.11,<3.13` to match the supported/tested baseline.
- `psutil` was added as an optional `system` extra because `resource_gate.py` uses it optionally and
  degrades gracefully when it is absent.
- No application source code was modified.

## 4. External dependency strategy

- No external Git dependency is required for UVIE runtime or development operation.
- `ligo_perception` is not installed or imported by UVIE.
- The lock file contains only resolved third-party dependencies.

## 5. Lock-generation procedure

The lock was generated from a clean virtual environment:

```powershell
python -m venv C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install --upgrade pip
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install .
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install .[dev]
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip freeze --local
```

The resulting lock excludes editable self and external dependencies. Runtime and development
dependencies are installed through the same clean procedure, with development dependencies provided
by the `dev` extra.

## 6. Clean virtual environment installation evidence

Environment:

- Python 3.12.10
- Windows 11, CPU-only
- 8 GB RAM

Procedure:

```powershell
python -m venv C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install --upgrade pip
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install .
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip install .[dev]
```

Result: installation completed successfully.

Dependency integrity:

```powershell
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pip check
```

Result: `No broken requirements found.`

## 7. Quality-gate results

Run in the clean virtual environment:

```powershell
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m pytest -q
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m ruff check .
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m ruff format --check .
C:\Users\Gyan4\AppData\Local\Temp\opencode\clean-venv\Scripts\python.exe -m mypy src
```

Results:

- `pytest -q` → 824 passed, 4 warnings
- `ruff check .` → All checks passed
- `ruff format --check .` → 4 files would be reformatted. These are documentation files containing
  Python code blocks, not source code. `ruff format --check src tests` remains clean.
- `mypy src` → no issues in 79 source files

The additional warning in the clean environment is a FastAPI telemetry deprecation warning and does
not indicate a test failure.

## 8. Remaining limitations

- The lock file is generated from a Windows 11 CPU-only environment and is not platform-marked for
  Linux or macOS.
- The lock file includes development dependencies because the documented workflow installs the `dev`
  extra in the same environment.
- `psutil` is optional and is installed only through the `system` extra.
- Optional runtime components (Ollama, Tesseract-OCR, FFmpeg) are not included in the lock.
- A clean-environment installation was tested on the current Windows 11 machine, but not on a second
  machine.
- No dependency hashes are included.

## 9. Final D2.1 verdict

**APPROVED WITH CONDITIONS**

The dependency lock and installation procedure now provide a defensible clean-environment reproduction
strategy. The remaining conditions are platform portability, optional runtime components, and
validation on a second machine.

## 10. Git changes remain uncommitted

No commit, push, tag, reset, clean, or stash was performed during D2.1. The working tree contains the
existing Phase A–C baseline commit plus uncommitted Phase D1/D2/D2.1 deliverables.
