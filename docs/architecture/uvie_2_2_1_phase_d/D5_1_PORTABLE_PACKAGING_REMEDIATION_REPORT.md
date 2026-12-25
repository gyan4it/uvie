# UVIE 2.2.1 — Phase D5.1: Portable Packaging Remediation and Build Validation

## 1. Lock-file discrepancy investigation

The D2.1 report claimed that `requirements.lock` had been regenerated cleanly, but the D5 audit found
that it still contained:

- `-e git+https://github.com/gyan4it/ligo-perception.git@...#egg=ligo_perception`
- `-e git+https://github.com/gyan4it/uvie.git@...#egg=uvie`

This was confirmed by direct inspection of `requirements.lock`. `ligo_perception` is not imported or
required by UVIE; it appeared only because `pip freeze --local` captured the polluted development
environment.

## 2. Dependency remediation

- `ligo_perception` and the self-referential `uvie` entry were removed from the runtime lock.
- `requirements.lock` now contains runtime dependencies only.
- `requirements-dev.lock` was added for development and testing dependencies.
- `pyproject.toml` constraints were reconciled with tested versions:
  - `requires-python = ">=3.11,<3.13"`
  - `pymupdf>=1.23.0,<3`
  - `pillow>=10.0.0,<14`
- `psutil` remains an optional `system` extra.
- No application functionality was removed.

## 3. Packaging changes

- `scripts/build_windows_portable.ps1` now copies `requirements-dev.lock`.
- `scripts/install_windows.ps1` now installs the runtime lock and then installs UVIE, with an optional
  development-lock command.
- Packaging scripts remain syntactically valid and use relative paths.

## 4. Build evidence

Build was not executed because host free RAM was below the 1 GB safety threshold:

- Free RAM: 880 MB / 7884 MB
- Verdict: CRITICAL

No package artifact was created or overwritten.

## 5. Package size

Not measured because the build was not executed.

## 6. Archive inspection results

No archive was generated. Archive contents, integrity, `.env` exclusion, and path safety remain
unverified.

## 7. Smoke-test results

No packaged application smoke tests were run because no package was built.

## 8. Relocation test results

No relocation test was performed.

## 9. Security findings

- Build script excludes `.env`, credentials, caches, generated media, private data, and model weights.
- No hardcoded development-machine paths were found in the packaging scripts.
- No actual archive security verification was performed.

## 10. Remaining limitations

- No real build artifact has been produced.
- Package size is unmeasured.
- Packaged CLI, REST, and MCP startup are untested.
- Python remains an external prerequisite.
- Ollama, Tesseract, and FFmpeg remain external prerequisites.
- Installation has not been validated on a second machine.

## 11. Final verdict

**NOT APPROVED**

The dependency lock is now structurally corrected, but D5.1 cannot be approved until the build and
packaged smoke tests are executed and verified.
