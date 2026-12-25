# UVIE 2.2.1 — Phase D12: Reproducible Portable Build Report

## Executive summary

The final D12 release candidate was built from the exact authorized committed source snapshot
`7498aa255100656e0ad2c875e3af44ddec9fbd26`.

Build and package validation passed. Installation, REST health, MCP startup, relocation, and version
reporting all passed in an isolated temporary directory.

Final verdict: **APPROVED WITH CONDITIONS**.

## Git source verification

- Branch: `feature/p15-security-release`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Baseline tag: `v2.2.1-phase-c-baseline` → `89ca79320145059fece1d369a384d7f7c369d510`
- Tag type: lightweight commit tag
- Ancestry: baseline tag is an ancestor of HEAD.

## Baseline tag investigation

Both reported commits exist. The tag points to `89ca79320145059fece1d369a384d7f7c369d510`, which is
an ancestor of the authorized D11 commit. No tag was moved, deleted, or recreated.

## Isolated source checkout

- Worktree: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Quality gates:
  - `pytest -q` → 864 passed, 3 warnings
  - `ruff check src tests` → clean
  - `ruff format --check src tests` → 168 files already formatted
  - `mypy src` → no issues in 81 source files

## Resource gate

- Free RAM before build: 1390 MB / 7884 MB
- Verdict: above the 1 GB hard minimum, caution below 1.5 GB.

## Build evidence

- Exact command: `powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1`
- Exit code: 0
- Duration: 3.775 seconds
- Source commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Output directory: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable`
- ZIP archive: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable.zip`
- Directory size: 1,768,152 bytes
- ZIP size: 712,123 bytes
- File count: 342
- Directory count: 65
- ZIP entry count: 347

## Package validation

- Package version: `2.2.1`
- `uvie --version`: `uvie 2.2.1`
- Embedded package metadata: `2.2.1`
- Production lockfile included.
- Required scripts and source files present.
- No `.env`.
- No `.git`.
- No development virtual environment.
- No private data or model weights.
- No unsafe archive paths.
- No editable dependencies.
- ZIP integrity: PASS.
- Payload match: PASS.

## Installation smoke tests

- Fresh installation: PASS
- `pip check`: PASS
- `uvie doctor --json`: PASS
- REST `/v1/health`: PASS
- MCP startup and shutdown: PASS
- `uvie --version`: `uvie 2.2.1`
- `pip show uvie`: `Version: 2.2.1`
- Relocation: PASS

## SHA-256

```
e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde
```

## Artifact comparison

The D12 candidate is distinct from the previous stale candidate:

- Previous ZIP: `dist\uvie-2.2.1-windows-portable.zip`
- Previous SHA-256: `676f715a375ac7c2109a10d09dd5b39f4c47ac9b1a291f1501c95cdb4867668c`
- New D12 ZIP: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable.zip`
- New D12 SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`

## Manifest changes

The release manifest was updated with the D12 candidate's size, file counts, SHA-256, source commit,
and build source provenance status.

## Remaining limitations

- Second-machine validation has not been performed.
- The D12 artifact is outside the repository's `dist/` directory.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.

## Final verdict

**APPROVED WITH CONDITIONS**

The D12 release candidate is verified and ready for authorized release handling. No commit, tag,
push, deployment, or modification of the previous artifact was performed.