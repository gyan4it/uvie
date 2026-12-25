# UVIE 2.2.1 — Phase D7: Release Candidate and Final Acceptance Report

## 1. Executive summary

UVIE 2.2.1 is ready for release engineering review as **APPROVED WITH CONDITIONS**.

The implementation passed the full automated quality gates, produced a verified portable Windows
distribution, installed successfully into a fresh package-local virtual environment, passed REST and
MCP smoke tests, passed a relocation test, and completed live Ollama detection and vision inference.

## 2. Scope

Phase D7 is a final validation and documentation phase. No source code was changed.

## 3. Repository state

- Branch: `feature/p15-security-release`
- HEAD: `89ca79320145059fece1d369a384d7f7c369d510`
- Baseline tag: `v2.2.1-phase-c-baseline`
- Working tree contains Phase D1–D7 deliverables and the portable distribution under `dist/`.

## 4. Baseline reference

- Phase C baseline: 824 passed, 3 warnings.
- Phase D6.2 baseline: 859 passed, 3 warnings.
- D7 final: 859 passed, 3 warnings.

## 5. Phase D acceptance status

- D1: PASS WITH LIMITATIONS
- D2: NOT APPROVED, then remediated in D2.1
- D2.1: APPROVED WITH CONDITIONS
- D3: APPROVED WITH CONDITIONS
- D4: APPROVED WITH CONDITIONS
- D5: NOT APPROVED, then remediated in D5.1 and D5.1.1
- D5.1: NOT APPROVED
- D5.1.1: APPROVED WITH CONDITIONS
- D6: APPROVED WITH CONDITIONS
- D6.1: APPROVED WITH CONDITIONS
- D6.2: APPROVED WITH CONDITIONS

## 6. Quality-gate evidence

- `pytest -q` → 859 passed, 3 warnings
- `ruff check src tests` → clean
- `ruff format --check src tests` → 167 files already formatted
- `mypy src` → no issues in 81 source files

## 7. Build evidence

- Build command: `powershell -ExecutionPolicy Bypass -File scripts\build_windows_portable.ps1`
- Exit code: 0
- Duration: 3.958 seconds
- Portable directory: `dist\uvie-2.2.1-windows-portable`
- ZIP archive: `dist\uvie-2.2.1-windows-portable.zip`
- Directory size: 1,677,383 bytes
- ZIP size: 679,764 bytes
- File count: 327
- Directory count: 65
- ZIP integrity: `testzip()` returned `None`
- ZIP entry count: 332
- No unsafe archive paths
- No `.env`, `.git`, development virtual environment or forbidden generated media

## 8. Package integrity evidence

- Required application files present.
- Runtime scripts present.
- Configuration templates present.
- Runtime and development lock files present.
- Version metadata present.
- Portable README present.
- `.env` excluded.
- External editable and self-referential dependencies excluded.

## 9. Installation and runtime evidence

- Fresh package installation succeeded.
- `pip check` reported no broken requirements.
- `uvie doctor --json` exited 0.
- REST `/v1/health` returned HTTP 200.
- MCP started and exited cleanly.
- Configuration loading reported `ok`.
- Ollama detection reported `not_configured` without downloading a model.
- Relocation to a separate temporary directory succeeded and `uvie doctor --json` exited 0.

## 10. Live Ollama evidence

- Ollama executable found.
- Server reachable.
- `/api/tags` returned `qwen2.5vl:3b`, `qwen2.5:1.5b-local`, and `qwen2.5:1.5b`.
- `/api/show` reported `capabilities: ["completion", "vision"]`.
- Service status: `ready`.
- Minimal vision inference succeeded.
- Inference summary: `The image is a solid red color.`
- Inference duration: 66026 ms.
- No model was downloaded or changed.

## 11. Security findings

- No secrets packaged.
- No private data packaged.
- No model weights packaged.
- `.env` excluded.
- REST defaults to loopback.
- Path access restricted to configured roots.
- Temporary files are private and cleaned.
- No unsafe archive paths.
- No destructive operations against user data.

## 12. Performance measurements

- Full suite: 859 passed, 3 warnings in 30.35 s.
- Ruff: clean.
- Mypy: no issues in 81 source files.
- Package build: 3.958 seconds.
- Portable directory size: 1,677,383 bytes.
- ZIP size: 679,764 bytes.
- Live Ollama inference: 66026 ms.

## 13. Second-machine validation status

**NOT TESTED.**

No second Windows 11 machine was available. A reproducible checklist is provided in
`D7_RELEASE_CANDIDATE_AND_FINAL_ACCEPTANCE.md`.

## 14. Remaining conditions

- Second-machine validation has not been performed.
- No installer executable is provided.
- `uvie --version` reports package metadata only.
- Python, Ollama, Tesseract and FFmpeg remain external prerequisites.
- Live model quality has been verified only for a single 64x64 image.

## 15. Release recommendation

**APPROVED WITH CONDITIONS**

UVIE 2.2.1 is technically and operationally ready for Windows portable distribution on the tested
host. The remaining conditions are external-machine validation and the documented external runtime
prerequisites. No critical release blocker remains.