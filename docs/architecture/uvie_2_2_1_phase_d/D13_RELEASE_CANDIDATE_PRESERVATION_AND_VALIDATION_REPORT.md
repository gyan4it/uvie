# UVIE 2.2.1 — Phase D13: Release Candidate Preservation and Validation Report

## Executive summary

The exact D12 release candidate was preserved in `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\` and independently
verified. Its SHA-256 matches the original artifact.

Final verdict: **APPROVED FOR RELEASE CANDIDATE HANDOVER**.

## Source commit

`7498aa255100656e0ad2c875e3af44ddec9fbd26`

## Original artifact

- Path: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable.zip`
- Size: 712,123 bytes
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`

## Preserved artifact

- Path: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Size: 712,123 bytes
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`

## Independent verification

- ZIP integrity: PASS
- Entry count: 347
- Package version: 2.2.1
- Embedded package metadata version: 2.2.1
- `.env`: absent
- `.git`: absent
- Development virtual environment: absent
- Unsafe paths: none
- Editable dependencies: none
- Forbidden extensions: none

## Second-machine validation

`SECOND_MACHINE_VALIDATION = NOT TESTED`

## Security inspection

No secrets, credentials, private data, model weights, unsafe paths, or editable dependencies were
found.

## Release manifest

The release manifest was updated with the preserved candidate location and checksum.

## Remaining conditions

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.

## Stop conditions

No commit, tag, push, deployment, rebuild, deletion, or next phase was performed.