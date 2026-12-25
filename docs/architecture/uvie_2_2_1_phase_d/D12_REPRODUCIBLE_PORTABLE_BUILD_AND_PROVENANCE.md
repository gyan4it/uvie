# UVIE 2.2.1 — Phase D12: Reproducible Portable Build and Commit Provenance Verification

## 1. Purpose

Phase D12 builds and verifies the final portable release candidate from the exact authorized committed
source snapshot.

## 2. Git source verification

- Branch: `feature/p15-security-release`
- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Commit message: `release: prepare UVIE 2.2.1 release snapshot`
- Working tree at the committed snapshot: clean tracked files.
- The D11 report is intentionally preserved as an untracked file in the original repository and was
  not included in the build source.

## 3. Baseline tag investigation

- Tag `v2.2.1-phase-c-baseline` resolves to `89ca79320145059fece1d369a384d7f7c369d510`.
- Tag type: lightweight commit tag.
- Both reported commits exist in history.
- The tag is an ancestor of the authorized D11 commit.
- No tag was moved, deleted, or recreated.

## 4. Isolated source checkout

A Git worktree was created at:

`C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree`

Verified:

- HEAD: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Working tree: clean tracked files.
- Quality gates in the worktree:
  - `pytest -q` → 864 passed, 3 warnings
  - `ruff check src tests` → clean
  - `ruff format --check src tests` → 168 files already formatted
  - `mypy src` → no issues in 81 source files

## 5. Resource and environment gate

- Free RAM before build: 1390 MB / 7884 MB
- Verdict: above the 1 GB hard minimum; caution below 1.5 GB.
- Build proceeded because the portable build is lightweight and no memory-pressure failure occurred.

## 6. Portable package build

Exact command:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1
```

Executed in the isolated worktree.

Result:

- Exit code: 0
- Duration: 3.775 seconds
- Portable output directory: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable`
- ZIP archive: `C:\Users\Gyan4\AppData\Local\Temp\opencode\d12-worktree\dist\uvie-2.2.1-windows-portable.zip`
- Directory size: 1,768,152 bytes
- ZIP size: 712,123 bytes
- File count: 342
- Directory count: 65
- ZIP entry count: 347

## 7. Package validation

Verified:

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
- ZIP contents match staged directory.

## 8. Installation smoke test

A fresh package-local virtual environment was installed successfully.

Verified:

- Installation exit code: 0.
- `pip check`: no broken requirements.
- `uvie doctor --json`: exit 0.
- REST `/v1/health`: HTTP 200.
- MCP startup and shutdown: clean exit code 0.
- `uvie --version`: `uvie 2.2.1`.
- `pip show uvie`: `Version: 2.2.1`.
- Relocation: doctor exited 0 after copying the package.

No models were downloaded and no Ollama configuration was changed.

## 9. Artifact integrity and provenance

- Source commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Branch: `feature/p15-security-release`
- Build date: 2026-12-25
- ZIP SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Archive integrity: PASS
- Payload comparison: PASS

`BUILD_SOURCE_COMMIT = 7498aa255100656e0ad2c875e3af44ddec9fbd26`

Bit-for-bit reproducibility was not independently demonstrated.

## 10. Release manifest

The release manifest was updated with:

- Actual package size: 712,123 bytes
- Staged directory size: 1,768,152 bytes
- Staged file count: 342
- Staged directory count: 65
- ZIP entry count: 347
- SHA-256: `e9fd06db02249a12faf5dbb4b72f05362d711bf9c0eee36aa2d7cd47f973bbde`
- Build source commit: `7498aa255100656e0ad2c875e3af44ddec9fbd26`
- Build source provenance: VERIFIED for the D12 candidate

The previous ZIP remains a stale candidate.

## 11. Remaining limitations

- Second-machine validation has not been performed.
- The new D12 artifact is outside the repository's `dist/` directory.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality was verified for one 64x64 image.

## 12. Final verdict

**APPROVED WITH CONDITIONS**

The D12 candidate was successfully built from the exact authorized committed source snapshot and passed
package validation and installation smoke tests. Remaining conditions are second-machine validation
and external runtime prerequisites. No commit, tag, push, deployment, or rebuild of the old ZIP was
performed.