# UVIE 2.2.1 — Phase D14: Final Release Readiness Report

## Executive summary

UVIE 2.2.1 is ready for controlled release handover as **APPROVED WITH CONDITIONS**.

The committed source snapshot, quality gates, portable artifact, SHA-256 checksum, and live Ollama
evidence are consistent. The existing `v2.2.1` tag points to an older commit and must be reconciled
before tag authorization. Second-machine validation has not been performed.

## Source verification

- Branch: `feature/p15-security-release`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Commit message: `release: prepare UVIE 2.2.1 release snapshot`
- Phase C baseline tag: `v2.2.1-phase-c-baseline` → `89ca79320145059fece1d369a384d7f7c369d510`

## Artifact verification

- Preserved ZIP: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Size: 712,123 bytes
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- ZIP integrity: PASS
- Entry count: 347
- Package version: 2.2.1
- Embedded package metadata version: 2.2.1
- No `.env`, `.git`, development virtual environment, private data, model weights, unsafe paths, or
  editable dependencies.

## Provenance evidence

- `BUILD_SOURCE_COMMIT = 7498aa255100656e0ad2c875e3af44ddec9fbd26`
- The D12 artifact was built from an isolated worktree at the authorized commit.
- The preserved D13 artifact is byte-for-byte identical to the D12 artifact.
- Bit-for-bit reproducibility was not independently demonstrated.

## Quality results

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files
- `uvie --version` → `uvie 2.2.1`
- `python -m pip show uvie` → `Version: 2.2.1`

## Security review

No critical or high-severity unresolved security finding was identified. REST defaults to loopback,
path access is restricted, temporary files are private, and user data is preserved by default.

## Remaining conditions

1. The existing `v2.2.1` tag points to `355b2dce3304e502f9c67bc4c02d820054127a53`, not the
   authorized release snapshot.
2. Second-machine validation has not been performed.
3. No installer executable is provided.
4. `uvie --version` reports package metadata only.
5. Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
6. Live model quality was verified for one 64x64 image.

## Tag preparation

- Proposed tag name: `v2.2.1`
- Proposed target commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Proposed tag message: `UVIE 2.2.1 release`
- Tag already exists and points to an older commit.
- Do not create, move, delete, or modify the tag without explicit authorization.

## Final release recommendation

**APPROVED WITH CONDITIONS**

UVIE 2.2.1 is ready for controlled release handover with documented conditions. The existing
`v2.2.1` tag must be reconciled before tag authorization. No commit, tag, push, deployment, or
publication was performed.