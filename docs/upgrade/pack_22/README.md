# UVIE 2.2 — Consolidated Upgrade and Validation Execution Pack

**Purpose:** One repository-grounded, phase-wise OpenCode assignment to improve UVIE's VLM inference reliability, evidence-grounded semantic perception, operational diagnostics and validation—while preserving the completed UVIE 2.0 core.

## Important status distinction

This pack is an engineering directive, not proof that UVIE 2.2 has been implemented. The uploaded UVIE 2.0 final report and VLM audit are preserved in `06_SOURCE_AUDITS/`. OpenCode must inspect the actual repository and independently verify the reported state before making changes.

## Start here

1. Read `01_GOVERNANCE/AGENTS.md`.
2. Read `01_GOVERNANCE/UVIE_2_2_MASTER_EXECUTION_PROMPT.md` in full.
3. Read `01_GOVERNANCE/OPENCODE_RUN_INSTRUCTIONS.md`.
4. Read `02_ARCHITECTURE/UVIE_2_2_TARGET_ARCHITECTURE.md`.
5. Read `03_EXECUTION/PHASE_WISE_EXECUTION_PLAN.md`.
6. Read `04_VALIDATION/VLM_BENCHMARK_AND_ACCEPTANCE_SPEC.md`.
7. Inspect the actual repository, preserve uncommitted work, establish a baseline, then execute all applicable phases without routine phase-by-phase user approval.

## UVIE 2.2 objective

Keep the UVIE 2.0 deterministic perception foundation. Add a Vision Inference Reliability Layer between the VLM adapter and EvidenceFusion. Use the currently available `qwen2.5vl:3b` Ollama model as the only configured VLM. Do not install, download, or switch to another VLM unless the user separately authorizes it.

The objective is not to force the model to succeed on every page. The objective is to ensure every inference attempt ends in a valid, traceable structured result or an explicit, diagnosable failure—and that deterministic analysis remains useful when the VLM fails.

## Source documents

- `06_SOURCE_AUDITS/UVIE_2_0_FINAL_UPGRADE_REPORT.md`
- `06_SOURCE_AUDITS/UVIE_Not_Fixable_And_VLM_Validation_Audit.md`
- `06_SOURCE_AUDITS/uvie limitation.md`
- Previous UVIE 2.0 project pack in `07_UVIE_2_0_BASELINE/`

## Non-negotiable constraints

- Preserve local-first and open-source-first operation; no paid/cloud inference dependency.
- Keep `qwen2.5vl:3b` as the only configured VLM for this programme.
- Do not assume a GPU is available. Detect and report actual execution provider.
- Do not infer a 10–50x GPU speedup; measure if hardware changes.
- Do not automatically download models or install large dependencies.
- Preserve existing UVIE 2.0 interfaces and deterministic functionality.
- Do not automatically activate previously deferred scope such as video perception, distributed queues, multi-client concurrency, scanner hardware validation, or full-resolution VLM inference.
- Do not mark an empty model response as successful.
- Do not mark a VLM-only claim VERIFIED.
- Do not fabricate benchmark scores, tests, source assets, or implementation status.
- Human visual review remains necessary for subjective print-quality sign-off.

## Completion

The final output must be a repository report with exact test commands/results, model/runtime details, repeated-run stability, latency and full-process memory measurements, historical case outcomes, security/compatibility review, limitations and a release recommendation.
