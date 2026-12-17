# OpenCode AI — Execution Instructions

## Session bootstrap

Paste or configure the following as the project task:

> Read `00_Governance/AGENTS.md`, `00_Governance/UVIE_2_0_MASTER_PROMPT.md`, and all specifications in this pack. You are authorized to conduct the complete UVIE 2.0 upgrade autonomously within the repository. Do not use a one-by-one approval workflow. First inspect the actual repository and current state, preserve user changes, create a baseline, then implement all applicable phases in dependency order. Run tests and benchmarks, update the tracker and execution log, and produce the evidence-backed final report. Do not fabricate implementation status or test results. Ask only for genuine blockers or destructive/irreversible decisions.

## Suggested OpenCode workflow

1. Start OpenCode at the UVIE repository root, not at the ZIP extraction parent.
2. Ensure Git is initialized and inspect `git status`, current branch and remotes.
3. Extract this pack into the repository or copy its governance/specification files into the existing docs structure. Do not overwrite existing authority files without comparing them.
4. Provide `00_Governance/UVIE_2_0_MASTER_PROMPT.md` as the top-level task.
5. Allow repository-wide read access and normal local test/build commands.
6. Review any proposed destructive shell command, dependency installation, model download, migration, or network operation before execution.
7. Ask OpenCode to maintain a single source of truth for tracker, decisions, execution log and final report.
8. At completion, inspect Git diff and final report.

## Execution style

- Use subagents only if supported and useful; assign bounded tasks with explicit file ownership and integration tests.
- Avoid multiple agents editing the same core contracts simultaneously.
- Prefer small coherent changesets, but execute the whole programme without pausing for routine user approval.
- Do not run several large VLM jobs concurrently on constrained hardware.
- Do not automatically download model weights.
- Prefer existing dependency versions and adapters unless a measured need justifies change.
- Do not expose document contents in logs or external services.

## Required status protocol

Tracker statuses: `NOT STARTED`, `IN PROGRESS`, `BLOCKED`, `DONE`, `NOT APPLICABLE`.

Each completed item must include:
- implementation reference (file/module/commit);
- test command;
- observed result;
- evidence/report location.

A task is not DONE if tests were not run or the relevant behaviour was not verified.

## Completion response expected from OpenCode

Return:
- final report path;
- release recommendation;
- phase completion summary;
- tests and exact counts;
- performance/resource results;
- unresolved blockers and risks;
- changed files summary;
- Git status/commit summary;
- exact commands to reproduce validation.

If OpenCode cannot access the repository, say so explicitly and stop short of claiming code changes.
