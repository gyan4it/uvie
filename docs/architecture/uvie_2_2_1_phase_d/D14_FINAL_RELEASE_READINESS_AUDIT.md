# UVIE 2.2.1 — Phase D14: Final Release Readiness and Tag Authorization Audit

## 1. Executive summary

UVIE 2.2.1 is structurally verified and ready for controlled release handover as **APPROVED WITH
CONDITIONS**.

The committed source snapshot, quality gates, portable artifact, SHA-256 checksum, and live Ollama
evidence are consistent. However, an existing `v2.2.1` tag points to an older commit, and
second-machine validation has not been performed.

## 2. Source verification

- Branch: `feature/p15-security-release`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Commit message: `release: prepare UVIE 2.2.1 release snapshot`
- Phase C baseline tag: `v2.2.1-phase-c-baseline` → `89ca79320145059fece1d369a384d7f7c369d510`
- Working tree: modified tracked files plus untracked Phase D deliverables; no source reset or clean was performed.

## 3. Artifact verification

- Preserved ZIP: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Size: 712,123 bytes
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- ZIP integrity: PASS
- Entry count: 347
- Package version: 2.2.1
- Embedded package metadata version: 2.2.1
- No `.env`, `.git`, development virtual environment, private data, model weights, unsafe paths, or
  editable dependencies.

## 4. Provenance evidence

- `BUILD_SOURCE_COMMIT = 7498aa255100656e0ad2c875e3af44ddec9fbd26`
- The D12 artifact was built from an isolated worktree at the authorized commit.
- The preserved D13 artifact is byte-for-byte identical to the D12 artifact.
- Bit-for-bit reproducibility was not independently demonstrated.

## 5. Quality results

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files
- `uvie --version` → `uvie 2.2.1`
- `python -m pip show uvie` → `Version: 2.2.1`

## 6. Security review

- No secrets or credentials packaged.
- No private data or model weights packaged.
- REST defaults to loopback.
- Path access restricted to configured roots.
- Temporary files are private and cleaned.
- Uninstaller preserves user data by default.
- Backup integrity verified.
- No critical or high-severity unresolved security finding was identified.

## 7. Remaining conditions

1. `v2.2.1` already exists and points to commit `355b2dce3304e502f9c67bc4c02d820054127a53`, not the
   authorized release snapshot `7498aa255100656e0ad2c875e3af44ddec9fbd26`.
2. Second-machine validation has not been performed.
3. No installer executable is provided.
4. `uvie --version` reports package metadata only.
5. Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
6. Live model quality was verified for one 64x64 image.

## 8. Tag preparation

Proposed tag:

- Name: `v2.2.1`
- Target commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Message: `UVIE 2.2.1 release`

The tag already exists and points to an older commit. Do not create, move, delete, or modify it
without explicit authorization.

Tag authorization checklist:

- Target commit verified: YES
- Commit message verified: YES
- Artifact filename verified: YES
- Artifact checksum verified: YES
- Release limitations documented: YES
- Second-machine validation: NOT TESTED
- Final approval required: YES

## 9. Final release recommendation

**APPROVED WITH CONDITIONS**

UVIE 2.2.1 is ready for controlled release handover with documented conditions. The existing
`v2.2.1` tag must be reconciled before tag authorization. No commit, tag, push, deployment, or
publication was performed.