# Git and Change Control

Before work: record `git status --short --branch`, branch and commit. Do not discard, reset, stash or overwrite user changes without authorization. Understand dirty files before creating a branch.

During work: make small phase-scoped changes; run focused tests then regression tests; commit coherent tested units; record commit IDs in tracker.

Before release: run `git diff --check`; inspect diff/status; ensure no secrets, model binaries, private benchmark assets or sensitive reports are staged. Report dirty files honestly. Do not publish/tag unless existing policy permits.

Rollback only the specific regression-causing commit where possible. Never reset shared or user work. Document rollback and verification.
