# UVIE 2.2.1 — Phase D9: Release Metadata Reconciliation Report

## 1. Initial inconsistencies

- `pyproject.toml` reported `0.1.0`.
- `uvie --version` reported `uvie 0.1.0`.
- Several release-facing documents reported `0.1.0`.
- The release manifest reported `2.2.1` but did not record the SHA-256 checksum.
- The existing portable ZIP was built before version reconciliation and is a stale candidate.

## 2. Version-source audit

Authoritative source after D9: `pyproject.toml` (`version = "2.2.1"`).

Derived sources updated:

- `src/uvie/__init__.py`
- `src/uvie/cli.py`
- `src/uvie/observability/tracing.py`
- `src/uvie/api/app.py`
- release-facing documentation

## 3. Changes performed

- Changed `pyproject.toml` version to `2.2.1`.
- Updated package metadata fallback and version reporting.
- Updated release-facing documentation.
- Updated the release manifest with SHA-256 and stale-candidate classification.
- Added `tests/unit/test_version_reporting.py`.

## 4. Version verification evidence

- `python -m pip show uvie` → `Version: 2.2.1`
- `uvie --version` → `uvie 2.2.1`
- `uvie.__version__` → `2.2.1`
- Version tests: 5 passed.

## 5. Test results

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files

## 6. Manifest reconciliation

- Product: UVIE
- Version: 2.2.1
- SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- Existing artifact status: STALE CANDIDATE
- Build source provenance: NOT FULLY VERIFIED

## 7. Existing artifact classification

The existing ZIP is classified as **STALE CANDIDATE** because it was built before version
reconciliation and its embedded `pyproject.toml` still reports `0.1.0`.

## 8. Build provenance assessment

`BUILD_SOURCE_PROVENANCE = NOT FULLY VERIFIED`

The artifact was built from the current uncommitted working tree. The final artifact must be rebuilt
from an authorized committed source snapshot.

## 9. Second-machine validation status

NOT TESTED.

## 10. Remaining release conditions

1. Rebuild the portable artifact from a committed source snapshot.
2. Perform second-machine validation.
3. Decide whether `uvie --version` should report a more detailed version string.
4. Keep external runtime prerequisites documented.

## 11. Recommended next action

Establish a committed release snapshot, rebuild the portable artifact, and perform second-machine
validation before final release authorization.

## 12. Final verdict

**APPROVED FOR RELEASE SNAPSHOT PREPARATION**

Version metadata is now consistent, the manifest records the verified checksum, and the reproducible
build procedure is documented. The existing ZIP remains a stale candidate and must be rebuilt from
an authorized committed source snapshot. No commit, tag, push, deployment, or rebuild was performed.