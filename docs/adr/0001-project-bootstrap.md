# ADR-0001: Project bootstrap and repository governance

## Status

Proposed

## Decision

Bootstrap the UVIE repository under `uvie/` with the approved directory
layout from `00_PROJECT_README_AND_ARCHITECTURE.md` §9. Initialize a git
repository on `main`, add conventional-commit governance, quality gates
(ruff, mypy, pytest), and required repository files (AGENTS.md, README.md,
CHANGELOG.md, CONTRIBUTING.md, SECURITY.md, LICENSE, pyproject.toml,
.gitignore, .env.example).

## Rationale

The MDC requires P00 (repository bootstrap, Git, docs and CI skeleton) to
complete before any behaviour is implemented. The architecture document
defines the target layout; the governance document defines branch naming,
commit conventions and quality gates.

## Consequences

- All Python source lives under `uvie/src/uvie/`.
- Docs live under `uvie/docs/`.
- No model weights, datasets, private media or secrets are tracked.
- Real-model tests are opt-in (`-m real_model`) and excluded from the
  default suite.
- Python target is 3.11/3.12 per the technology baseline; the development
  machine runs Python 3.14.7 and must be validated against pinned wheels.
