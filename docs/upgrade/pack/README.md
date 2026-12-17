# UVIE 2.0 — Upgrade Execution Pack

**Purpose:** Give OpenCode AI one coherent, repository-grounded instruction set to audit, upgrade, test, and report on the complete UVIE vision/perception system.

**Operating principle:** Execute the full upgrade as a coordinated, phase-wise programme. Do not stop after each phase to ask the user for routine approval. Do not implement blindly: first inspect the actual repository, preserve working functionality, establish a baseline, then execute the phases in dependency order. Pause only for a genuine blocker, destructive action, missing credential, ambiguous product decision, or a change that cannot safely be inferred.

## What this pack is

This is a project-control and engineering specification derived from the supplied `UVIE Limitations — Observed During Book 1 EN Audit (2026-12-11)` and the subsequent architecture decision to evolve UVIE into a hybrid, evidence-driven perception system.

It is **not** a claim that the current repository has been inspected. OpenCode must inspect the repository and reconcile these documents with actual code before changing it.

## Start here

1. Open `00_Governance/AGENTS.md`.
2. Read `00_Governance/UVIE_2_0_MASTER_PROMPT.md` in full.
3. Read `00_Governance/OPENCODE_EXECUTION_INSTRUCTIONS.md`.
4. Read architecture, requirements, execution, and testing specifications.
5. Inspect repository status, current branch, tests, entry points, APIs/MCP tools, configuration, and existing documentation.
6. Execute the complete programme, maintaining `UPGRADE_TRACKER.md` and an evidence-backed final report.

## Folder map

- `00_Governance/` — authority, agent contract, master prompt, execution policy.
- `01_Architecture/` — target architecture, ADRs, module boundaries, data contracts.
- `02_Requirements/` — functional/non-functional requirements and verification rules.
- `03_Execution/` — phase-wise implementation plan, task register, risk register.
- `04_Testing/` — baseline, benchmark, test and release strategy.
- `05_Reports/` — final report template and evidence requirements.
- `06_Source_Baseline/` — original limitations note supplied for this upgrade.

## User/product constraints to preserve

- Local-first and open-source-first; no paid API or cloud dependency as a requirement.
- Existing UVIE functionality and interfaces must be preserved unless repository evidence proves a change is necessary and migration is documented.
- Resource-aware execution: bounded concurrency, controlled VLM inference, caching, resumability, and measured memory/CPU use.
- A stronger VLM is optional and benchmark-gated, not an automatic replacement.
- Human visual review remains required for final print-quality sign-off.

## Definition of done

The programme is complete only when:
- all applicable phases are implemented or explicitly marked blocked/not applicable with evidence;
- existing tests and new tests have been run;
- six documented Book 1 failure cases are represented in regression tests;
- no unsupported model observation can be labelled a verified defect;
- findings are traceable to source evidence and page/region coordinates where applicable;
- performance and resource behaviour are measured;
- API/MCP/CLI integration is tested where those interfaces exist;
- documentation and configuration examples are updated;
- final report includes changes, test results, limitations, known risks, and reproducible commands.

Do not fabricate test outcomes, coverage, benchmark scores, repository structure, or completed work.
