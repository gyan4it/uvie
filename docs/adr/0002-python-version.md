# ADR-0002: Python version

## Status

Proposed

## Decision

Target Python 3.11 or 3.12 per the technology baseline (`00_PROJECT_README_AND_ARCHITECTURE.md` §10). Pin the exact version in `pyproject.toml` (`requires-python = ">=3.11,<3.14"`) and test against it in CI. The development machine currently runs Python 3.14.7.

## Rationale

The architecture pins 3.11 or 3.12 to ensure reproducible dependency resolution and compatibility with the pinned FastAPI, MCP SDK, OpenCV, and mypy toolchain. ruff 0.17.0, pytest 9.1.1 and mypy 2.4.0 all run on the machine, but FastAPI/MCP/OpenCV wheel availability on 3.14 has not been verified.

## Consequences

- Dependencies must install and pass tests on Python 3.11/3.12.
- The dev machine's Python 3.14.7 may be used for local development only if all pinned wheels resolve; otherwise install a managed 3.11/3.12.
- `pyproject.toml` excludes 3.14 until validated.

## Open choice

Whether to validate 3.14.7 or require a managed 3.11/3.12 installation on the dev workstation.
