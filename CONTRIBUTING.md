# Contributing

## Development workflow

1. Create a feature branch from `main`: `feature/<phase>-<short-name>`.
2. Implement small, reviewable increments with tests.
3. Run `ruff check`, `ruff format --check`, `mypy src` and `pytest`.
4. Open a pull request against `main`.
5. Ensure the PR checklist in `docs/GIT_GOVERNANCE_AND_RELEASE.md` passes.

## Commit convention

Use Conventional Commits, e.g. `feat: add image analysis application service`.

## License

See LICENSE. No model weights, datasets, private media or secrets may be
committed.
