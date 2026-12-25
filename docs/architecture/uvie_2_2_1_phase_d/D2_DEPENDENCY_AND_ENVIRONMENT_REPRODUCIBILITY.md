# UVIE 2.2.1 — Phase D2: Dependency and Environment Reproducibility

## 1. Purpose

Phase D2 documents and fixes the reproducible dependency and environment baseline for UVIE 2.2.1.
It does not change runtime behavior.

## 2. Environment baseline

| Field | Value |
|-------|-------|
| Python | 3.12.10 (project supports 3.11 and 3.12) |
| Operating system | Windows 11 |
| Hardware | Intel i3-1115G4, 8 GB RAM, CPU-only |
| Virtual environment | `.venv` |
| Package manager | pip |
| Build backend | Hatchling |
| Lock file | `requirements.lock` |

## 3. Dependency strategy

- Production dependencies are declared in `pyproject.toml` with upper bounds.
- Runtime dependencies are recorded in `requirements.lock`.
- Development dependencies are recorded separately in `requirements-dev.lock`.
- Development dependencies are installed with `python -m pip install -e ".[dev]"`.
- Optional system-monitoring support is available through `python -m pip install -e ".[system]"`.
- Optional runtime components (Ollama, Tesseract-OCR, FFmpeg) are documented but are not hard
  dependencies.
- No model weights, datasets, `.env`, or machine-specific files are included.

## 4. Reproduction steps

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.lock
python -m pip install -e ".[dev]"
python -m pip install -r requirements-dev.lock
python -m pip check
python -m pytest
ruff check .
ruff format --check .
mypy src
```

## 5. Verification

The verified environment produced:

- `pytest -q` → 824 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 161 files already formatted
- `mypy src` → no issues in 79 source files

## 6. Notes

- The development machine may report Python 3.14 for the system interpreter; the project requires 3.11 or 3.12.
- `.env` is gitignored and must never be committed.
- `requirements.lock` records the runtime dependency set generated from a clean virtual environment.
- `requirements-dev.lock` records development and testing dependencies.
- Development dependencies are installed separately through the `dev` extra or `requirements-dev.lock`.
- Optional `psutil` support is installed through the `system` extra.
- Optional runtime components must be installed separately according to `docs/INSTALL.md`.

## 7. Stop condition

Phase D2 is complete. No deployment, publishing or commit was performed.
