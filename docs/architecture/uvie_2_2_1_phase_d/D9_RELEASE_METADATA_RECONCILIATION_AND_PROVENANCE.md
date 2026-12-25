# UVIE 2.2.1 — Phase D9: Release Metadata Reconciliation and Provenance Preparation

## 1. Purpose

Phase D9 reconciles version metadata, package metadata, CLI version reporting, tests, and the release
manifest. It does not create a commit, tag, push, deployment, or new release artifact.

## 2. Version-source audit

Authoritative and derived version sources before D9:

- `pyproject.toml`: `0.1.0`
- `src/uvie/__init__.py`: `__version__ = "0.1.0"`
- `src/uvie/cli.py`: fallback `"0.1.0"`
- `src/uvie/observability/tracing.py`: `subsystem_version = "0.1.0"`
- `src/uvie/api/app.py`: FastAPI application version `"0.1.0"`
- `docs/MANIFEST.md`, `docs/INSTALL.md`, `docs/LIMITATIONS.md`, `docs/RELEASE_NOTES.md`,
  `docs/TROUBLESHOOTING.md`: `0.1.0`
- Release manifest and Phase D documents: `2.2.1`
- Portable package `VERSION.txt`: `2.2.1`
- Existing ZIP embedded `pyproject.toml`: `0.1.0`

Root cause: the package metadata remained at the original pre-release version while the release
documentation and portable package metadata used `2.2.1`.

## 3. Version reconciliation

Changes made:

- `pyproject.toml`: `version = "2.2.1"`
- `src/uvie/__init__.py`: dynamic package metadata with fallback `2.2.1`
- `src/uvie/cli.py`: fallback `2.2.1`
- `src/uvie/observability/tracing.py`: `subsystem_version = "2.2.1"`
- `src/uvie/api/app.py`: application version `2.2.1`
- Release-facing documentation headers updated from `0.1.0` to `2.2.1`
- `docs/architecture/uvie_2_2_1_phase_d/UVIE_2_2_1_RELEASE_MANIFEST.md`: SHA-256, provenance and
  stale-candidate classification added

No unrelated functionality was modified.

## 4. Version verification

After reinstalling the editable package:

- `python -m pip show uvie` reports `Version: 2.2.1`
- `uvie --version` reports `uvie 2.2.1`
- `uvie.__version__` reports `2.2.1`

## 5. Existing artifact classification

The existing ZIP is classified as **STALE CANDIDATE**.

Reason: it was built before version reconciliation. Its embedded `pyproject.toml` still reports
`0.1.0`, while its `VERSION.txt` reports `2.2.1`.

The ZIP must not be represented as the final verified 2.2.1 artifact.

## 6. Reproducible build procedure

After separate commit authorization, the final artifact must be built from a clean committed source
snapshot:

1. Verify branch and clean working tree.
2. Verify Python 3.11 or 3.12.
3. Install dependencies from `requirements.lock`.
4. Run:
   ```powershell
   python -m pytest
   ruff check .
   ruff format --check .
   mypy src
   python -m pip check
   ```
5. Record the source commit.
6. Run:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1
   ```
7. Verify archive integrity, file count, package size, and version metadata.
8. Recalculate SHA-256.
9. Update the release manifest.
10. Record build provenance.

## 7. Second-machine validation

No second Windows 11 machine was available. Status: **NOT TESTED**.

## 8. Quality gates

- `pytest -q` → 859 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 167 files already formatted
- `mypy src` → no issues in 81 source files
- `python -m pip show uvie` → `Version: 2.2.1`
- `uvie --version` → `uvie 2.2.1`

## 9. Remaining release conditions

- The existing ZIP is a stale candidate and must be rebuilt from an authorized committed snapshot.
- Second-machine validation has not been performed.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.

## 10. Recommended next action

Establish a committed release snapshot, rebuild the portable artifact, and perform second-machine
validation before final release authorization.

## 11. Stop condition

Phase D9 is complete. No commit, tag, push, deployment, rebuild, or next phase was started.