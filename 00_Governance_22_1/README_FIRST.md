# UVIE 2.2.1 — Semantic Vision Capability Recovery

This package directs OpenCode to diagnose and validate the existing local VLM pipeline before UVIE adds further features.

## Baseline to verify
The supplied UVIE 2.2 report stated: 359 tests passing (29 new VIRL tests), Ruff and mypy clean, current model `qwen2.5vl:3b` via Ollama, 12 real-model inferences with zero structured claims, latency around 124–195 seconds/page, UVIE RSS around 116–170 MB and Ollama resident memory around 3.2 GB. These are reported historical measurements, not fresh verification.

## Start
1. Place these files in the UVIE repository or a project-control directory.
2. Read `AGENTS.md`.
3. Give OpenCode `MASTER_EXECUTION_PROMPT.md`.
4. Require a repository/runtime audit before edits.
5. Track work in `PHASE_TRACKER.md`; record decisions in `DECISION_LOG.md`.
6. Use `RELEASE_ACCEPTANCE.md` for the final release decision.

## Scope
Keep the current `qwen2.5vl:3b` Ollama model and deterministic UVIE baseline. No model downloads/replacements, cloud inference, paid APIs, video, distributed processing, multi-worker VLM concurrency or broad UI/API redesign. Establish what works, what fails and why. Never manufacture successful claims.
