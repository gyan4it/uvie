# OpenCode Run Instructions — UVIE 2.2

## Start command/task

Start OpenCode from the actual UVIE repository root (`C:\UVIE\uvie` in the uploaded audit; verify this path still exists). Extract/copy this pack into the repository without overwriting existing governance files.

Give OpenCode this single task:

> Read `01_GOVERNANCE/AGENTS.md`, `01_GOVERNANCE/UVIE_2_2_MASTER_EXECUTION_PROMPT.md`, and every specification in this pack. Execute the complete UVIE 2.2 upgrade autonomously, phase by phase, without stopping for routine approval. Preserve the UVIE 2.0 baseline and uncommitted work. Use only the existing local `qwen2.5vl:3b` Ollama model. Diagnose and fix inference reliability, structured claim extraction, evidence integration and measured performance. Run real-model benchmarks where available, full regression tests, and produce the final evidence-backed report. Do not install/download/switch models or expand deferred scope. Never fabricate results.

## Operational precautions
- Inspect `git status` before editing.
- Do not run `git reset --hard`, `git clean`, forced checkout or broad destructive commands.
- Do not download model weights.
- Do not install GPU runtimes or drivers.
- Do not send documents to external services.
- Do not run parallel VLM calls.
- Real inference may take several minutes per page; use a bounded test set first.
- Keep test fixtures and report outputs separate from user source documents.

## Completion response expected
OpenCode must provide:
- Final report path.
- Release recommendation.
- Phase completion table.
- Exact tests and counts.
- Real VLM benchmark results and number of repeated runs.
- Empty/timeout/schema failure rates.
- Structured claims and evidence counts.
- EvidenceFusion validation.
- UVIE and Ollama memory measurements separately.
- CPU/GPU provider information.
- Remaining deferred/blocked items.
- Git branch/status and changed-file summary.
- Reproducible commands.
