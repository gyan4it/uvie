# UVIE 2.2.1 — Phase D13: Release Candidate Preservation and Independent Validation

## 1. Purpose

Phase D13 preserves the verified D12 release candidate in a stable location and independently
verifies its integrity.

## 2. D12 artifact availability

- Original D12 ZIP exists.
- Size: 712,123 bytes.
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Archive integrity: PASS.
- Package version: `2.2.1`.
- Embedded package metadata version: `2.2.1`.

## 3. Preserved release candidate

- Stable directory: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1`
- Preserved ZIP: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Original SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Preserved SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Hashes match: YES
- Original artifact preserved: YES

## 4. Independent artifact verification

- ZIP integrity: PASS (`testzip()` returned `None`).
- Entry count: 347.
- No `.env`.
- No `.git`.
- No development virtual environment.
- No private data.
- No model weights.
- No unsafe archive paths.
- No editable dependency entries.
- No forbidden generated-media extensions.
- Package version: `2.2.1`.
- Embedded package metadata version: `2.2.1`.

## 5. Release documentation consolidation

D12 reports and the updated release manifest are present in the main repository. The stable
preserved candidate location was added to the release manifest. No existing documentation was
overwritten.

## 6. Second-machine validation

`SECOND_MACHINE_VALIDATION = NOT TESTED`

No second Windows 11 machine was available. A reproducible external validation checklist is provided
in `D7_RELEASE_CANDIDATE_AND_FINAL_ACCEPTANCE.md`.

## 7. Security inspection

- No secrets or credentials were found.
- No private data or model files were found.
- No unsafe archive paths were found.
- The preserved ZIP is byte-for-byte identical to the original D12 ZIP.

## 8. Remaining release conditions

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.

## 9. Final verdict

**APPROVED FOR RELEASE CANDIDATE HANDOVER**

The exact D12 artifact is preserved in a stable location and independently verified. No rebuild,
commit, tag, push, deployment, or deletion was performed.