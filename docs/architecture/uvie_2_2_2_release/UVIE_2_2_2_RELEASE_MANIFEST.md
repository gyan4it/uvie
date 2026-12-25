# UVIE 2.2.2 Release Manifest

## Product

- Product: UVIE
- Version: 2.2.2
- Relationship to previous release: Migration from UVIE 2.2.1 to UVIE 2.2.2.
- Previous release tag: `v2.2.1` (preserved, not modified)
- Previous release tag target: `355b2dce3304e502f9c67bc4c02d820054127a53`
- Proposed future tag: `v2.2.2` (NOT CREATED)

## Source

- Branch: `feature/p15-security-release`
- Current committed source: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- BUILD_SOURCE_COMMIT = PENDING AUTHORIZED COMMIT
- BUILD_STATUS = NOT BUILT

## Package metadata

- `pyproject.toml` version: `2.2.2`
- `uvie.__version__`: `2.2.2`
- CLI version: `uvie 2.2.2`
- FastAPI application version: `2.2.2`
- Tracing subsystem version: `2.2.2`
- Package metadata (pip show): `2.2.2`

## Python compatibility

- Python: 3.11, 3.12

## External prerequisites

- Python 3.11 or 3.12
- Ollama (optional, for vision inference)
- Tesseract OCR
- FFmpeg (optional, for media processing)

## Quality gates

- `pytest -q` → 864 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 168 files already formatted
- `mypy src` → no issues in 81 source files

## Previous release preservation

- Previous version: 2.2.1
- Previous artifact: `C:\UVIE_RELEASES\UVIE_2.2.1_RC1\uvie-2.2.1-windows-portable.zip`
- Previous artifact SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Previous artifact size: 712,123 bytes
- Previous artifact status: PRESERVED, UNCHANGED

## Known limitations

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.
- New 2.2.2 artifact has not been built.

## Security findings

- No secrets or credentials packaged.
- No private data or model weights packaged.
- REST defaults to loopback.
- Path access restricted to configured roots.
- Temporary files are private and cleaned.
- Uninstaller preserves user data by default.
- Backup integrity verified.
- No critical or high-severity unresolved security finding was identified.

## Second-machine validation

- Status: NOT TESTED

## Artifact status

- BUILD_STATUS = NOT BUILT
- BUILD_SOURCE_COMMIT = PENDING AUTHORIZED COMMIT
- No new 2.2.2 portable ZIP has been created.
- The previous 2.2.1 ZIP remains the only verified artifact.