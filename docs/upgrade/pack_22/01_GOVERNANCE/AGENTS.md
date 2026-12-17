# AGENTS.md — UVIE 2.2 Execution Contract

## Authority
- Existing repository `AGENTS.md`, architecture rules and project governance remain authoritative. Compare before merging; never overwrite established project rules blindly.
- This pack defines the UVIE 2.2 upgrade objective.
- Actual source code, tests, configuration and runtime behaviour determine implementation truth.
- Uploaded reports are evidence of prior reported observations, not independently verified current state.

## Operating rules
1. Inspect before modifying. Record branch, commit, dirty state, runtime, dependencies, source tree, entry points, tests, CLI/API/MCP/SDK contracts, model adapter and current configuration.
2. Preserve uncommitted user changes. Never reset, clean, force checkout, overwrite user files, or perform destructive migrations.
3. Keep existing UVIE 2.0 deterministic functions and public interfaces working.
4. Use only the already configured `qwen2.5vl:3b` VLM. Do not download, install or switch models.
5. Keep all inference local through the existing Ollama integration. No paid APIs or cloud inference.
6. Treat model output as untrusted, probabilistic content. Validate schemas and sanitize text.
7. An empty response, `None`, malformed response or timeout is a failure/partial result, never a successful empty analysis.
8. VLM-only claims remain UNVERIFIED. No semantic assertion becomes VERIFIED without claim-specific corroborating evidence or an explicit human decision.
9. Preserve failures and contradictions in an audit trail; never silently discard them.
10. Use bounded sequential inference consistent with the existing resource constraint. Do not introduce concurrency or multi-client execution as part of this assignment.
11. Do not run full-resolution inference if prior scope explicitly deferred it. Use controlled region/crop experiments within the existing supported limits.
12. Measure complete Ollama + UVIE process memory where possible; clearly distinguish process RSS, system available memory, model load and application-only memory.
13. Avoid full document text in logs. Use page IDs, hashes, bounded excerpts and diagnostic codes.
14. Run focused tests after each coherent change and full regression at release gates.
15. Do not claim a phase complete without implementation references and test evidence.

## Autonomous execution
Execute the complete programme in phase order without pausing for routine user approval. Ask only for a genuine blocker, destructive/irreversible decision, missing authorization, or unavailable required source asset. If a noncritical component is unavailable, document it and continue with independent work.

## Required repository artefacts
Maintain:
- `UVIE_2_2_TRACKER.md`
- `UVIE_2_2_EXECUTION_LOG.md`
- repository baseline report
- ADRs/decision log
- VLM benchmark results and raw sanitized run metadata
- regression outcomes
- final report and rollback notes

## Completion discipline
Use statuses NOT STARTED, IN PROGRESS, BLOCKED, DONE, NOT APPLICABLE. DONE requires code reference, command, observed result and evidence path. Report failed, skipped, blocked and flaky tests separately.
