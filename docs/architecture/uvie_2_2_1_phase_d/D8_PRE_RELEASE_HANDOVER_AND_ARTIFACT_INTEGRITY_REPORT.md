# UVIE 2.2.1 — Phase D8 Pre-Release Handover Report

## Executive summary

The UVIE 2.2.1 Windows portable distribution is structurally valid and internally consistent. Its
SHA-256 checksum is:

`676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`

Build source provenance is **NOT FULLY VERIFIED** because the artifact was built from the current
uncommitted working tree.

Final handover verdict: **APPROVED WITH CONDITIONS**.

## Exact command results

- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- `git diff --check`: no whitespace errors
- ZIP size: 679,764 bytes
- SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- ZIP integrity: PASS
- ZIP entries: 332
- Staged files: 333
- Payload match: PASS
- Unsafe paths: none
- `.env` entries: none
- `.git` entries: none
- Development virtual environment entries: none
- Forbidden extensions: none
- Suspicious content: documentation references only, no secrets

## Outstanding conditions

1. Build source provenance is not fully verified.
2. `pyproject.toml` version (`0.1.0`) does not match release version (`2.2.1`).
3. SHA-256 is not recorded in the release manifest.
4. Second-machine validation has not been performed.

## Recommended next action

Establish a committed release snapshot, reconcile version metadata, and perform second-machine
validation before final release authorization. Do not commit, tag, push, or deploy without explicit
authorization.