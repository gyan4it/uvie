# UVIE 2.2.1 — Phase D10: Release Snapshot Pre-Commit Report

## Repository identity

- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- Working tree: modified tracked files plus untracked Phase D deliverables.

## Quality-gate status

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files

## Security findings

- No secrets, credentials, private data, model weights, `.git`, or development virtual environments
  are present in the intended release snapshot.
- No unsafe archive paths were found in the portable distribution.

## Version and manifest verification

- `pyproject.toml` version: `2.2.1`
- Installed package version: `2.2.1`
- CLI version: `uvie 2.2.1`
- Release manifest version: `2.2.1`
- SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- Build source provenance: NOT FULLY VERIFIED

## Release artifact status

The existing portable ZIP is a **STALE CANDIDATE** because it was built before version
reconciliation.

## Proposed commit file list

Include all modified tracked files and all untracked Phase D deliverables except generated runtime
artifacts and temporary test data.

## Proposed exclusions

- `.env`
- `.venv`, `venv`
- `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`
- `dist/`, `build/`
- `work/`, `tmp/`
- Generated media: `*.png`, `*.jpg`, `*.jpeg`, `*.webp`, `*.pdf`, `*.mp4`, `*.mov`, `*.avi`, `*.mkv`
- Model weights and private data

## Proposed commit message

`release: prepare UVIE 2.2.1 release snapshot`

## Proposed tag

`v2.2.1` (not created; requires explicit authorization)

## Outstanding release conditions

1. Build source provenance is not fully verified.
2. The existing portable ZIP is a stale candidate.
3. Second-machine validation has not been performed.
4. `uvie --version` reports package metadata only.
5. Python, Ollama, Tesseract and FFmpeg remain external prerequisites.

## Final recommendation

**APPROVED FOR COMMIT AUTHORIZATION**

The source tree is in a clean, verified, auditable state. The proposed commit list is complete and
excludes secrets, private data, and generated artifacts. The existing ZIP must be rebuilt and
re-verified after a committed release snapshot is established. No commit, tag, push, or deployment
was performed.