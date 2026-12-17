# AGENTS.md — UVIE 2.0 Repository Operating Contract

## Authority and precedence

1. Existing repository-level `AGENTS.md` and explicit project governance files remain authoritative where they define current project constraints. Merge this contract carefully; do not overwrite established rules.
2. This upgrade pack defines the target direction and execution requirements.
3. Actual source code, tests, configuration, and observed runtime behaviour define the current implementation state.
4. The supplied limitations report is evidence of observed behaviour during one Book 1 EN audit, not proof that every limitation exists in every repository build.
5. When documents conflict, record the conflict in an ADR or issue; do not silently choose or erase history.

## Core rules

- Inspect before modifying. Establish repository root, branch, clean/dirty state, language/runtime, dependencies, architecture, entry points, APIs, MCP tools, tests, and current documentation.
- Never assume file paths, module names, framework, model availability, or deployment topology. Discover them.
- Preserve backwards compatibility where practical. If a breaking change is essential, document migration, versioning, and rollback.
- Do not delete, reset, overwrite, reformat wholesale, or migrate user data without explicit authorization.
- Never commit secrets, tokens, private documents, model weights, generated audit artefacts, or large binary fixtures unless repository policy explicitly requires them.
- Use local/open-source components by default. No paid APIs, cloud inference, telemetry, or subscription services as required dependencies.
- Do not download or install large models automatically. Benchmark hardware fit and ask before large downloads or system-level changes.
- No network access is required for core operation. Optional online capabilities must be isolated, disabled by default, and documented.
- Do not claim an analysis is verified merely because a VLM produced it.
- Deterministic measurements and source-derived facts must be distinguishable from model inference.
- Every finding must carry provenance, method, location, confidence/quality metadata, and verification status.
- Do not convert a missing measurement into a negative finding. “Not detected” is not equivalent to “does not exist.”
- Human review is required for final subjective visual-quality and print-readiness sign-off.
- Keep changes modular, testable, typed where supported, and documented.
- Run targeted tests after each meaningful change and the full applicable suite at programme gates.
- Keep a continuously updated tracker and append-only execution log.

## Agent behaviour

- Work autonomously across the complete phase plan. Do not ask the user to approve each ordinary task or phase.
- Before coding, produce a repository-grounded baseline and implementation map in the working tree.
- Make reasonable reversible engineering decisions and record them.
- Ask only when blocked by a genuinely consequential ambiguity, destructive operation, credential, external purchase, or unresolvable product decision.
- If one optional component is unavailable, implement a graceful adapter/fallback and continue.
- Never hide failures. Report failed, skipped, flaky, blocked, and not-applicable tests separately.
- Do not manufacture test data that is represented as real-world validation. Label synthetic fixtures clearly.
- At completion, provide a concise executive summary plus detailed evidence-backed report.

## Required deliverables

Maintain or create, adapting existing equivalents:
- `UPGRADE_TRACKER.md`
- `UPGRADE_EXECUTION_LOG.md`
- repository audit/baseline report
- architecture decision records
- requirements-to-tests traceability
- benchmark fixtures and expected outcomes (where licensing permits)
- test results and reproducible commands
- final upgrade report
- rollback/migration notes

## Safety and privacy

- Treat uploaded books and documents as private project data.
- Do not upload documents to external services.
- Avoid logging full document text unless necessary; prefer page IDs, hashes, metrics, and bounded excerpts.
- Sanitize paths and user-supplied metadata.
- Validate untrusted PDF/image content and limit page count, dimensions, decompression, time, and memory.
