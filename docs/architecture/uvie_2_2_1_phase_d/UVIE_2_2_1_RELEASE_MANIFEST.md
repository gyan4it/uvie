# UVIE 2.2.1 Release Manifest

## Product identity

- Product: Universal Vision Intelligence Engine (UVIE)
- Version: 2.2.1
- Release target: Windows portable distribution
- Branch: `feature/p15-security-release`
- Git commit: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`
- Build date: 2026-12-25

## Package

- Package filename: `uvie-2.2.1-windows-portable.zip`
- Package size: 712,123 bytes
- Staged directory size: 1,768,152 bytes
- Staged file count: 342
- Staged directory count: 65
- ZIP entry count: 347
- ZIP integrity: PASS (`testzip()` returned `None`)
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Unsafe archive paths: none
- Build source commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Build source provenance: VERIFIED for the D12 candidate
- Preserved release candidate: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Preserved candidate SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Existing previous ZIP (`dist\uvie-2.2.1-windows-portable.zip`, SHA-256 `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`) remains a STALE CANDIDATE
- Existing artifact status: STALE CANDIDATE (built before version reconciliation; embedded `pyproject.toml` still reports `0.1.0`)

## Python compatibility

- Supported Python: 3.11, 3.12
- Verified Python: 3.12.10

## External prerequisites

- Ollama, optional
- Tesseract-OCR, optional
- FFmpeg/ffprobe, optional

## Test results

- Full pytest: 859 passed, 3 warnings
- Ruff: clean
- Ruff format: 167 files already formatted
- Mypy: no issues in 81 source files
- Packaged install: PASS
- Packaged doctor: PASS
- Packaged REST health: PASS
- Packaged MCP startup: PASS
- Relocation: PASS

## Live Ollama evidence

- Model: `qwen2.5vl:3b`
- Capabilities: `completion`, `vision`
- Inference result: `The image is a solid red color.`
- Inference duration: 66026 ms

## Build source provenance

- Build source provenance: NOT FULLY VERIFIED
- The existing ZIP was built from the uncommitted working tree.
- The existing ZIP is a STALE CANDIDATE after version reconciliation.

## Known limitations

- Second-machine validation: NOT TESTED
- No installer executable
- `uvie --version` reports package metadata only
- Python, Ollama, Tesseract and FFmpeg are external prerequisites
- Live model quality verified for one 64x64 image
- No automatic upgrade or rollback mechanism
- No persistent provenance store
- Existing portable ZIP is a stale candidate and must be rebuilt from an authorized committed snapshot

## Release recommendation

APPROVED WITH CONDITIONS