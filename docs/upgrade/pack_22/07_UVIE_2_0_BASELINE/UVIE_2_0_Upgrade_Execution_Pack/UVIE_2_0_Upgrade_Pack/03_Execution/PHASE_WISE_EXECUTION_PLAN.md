# UVIE 2.0 — Phase-Wise End-to-End Execution Plan

This is one integrated programme, not a sequence requiring user approval after every phase. Execute in order; maintain gates and parallelize only independent work.

| Phase | Workstream | Exit gate |
|---|---|---|
| 0 | Repository audit, baseline, reproduction | Existing state and risks documented; baseline tests run |
| 1 | Contracts, schemas, observability | Versioned contracts and compatibility adapters tested |
| 2 | Evidence/provenance/verification | VLM-only claims cannot be VERIFIED; conflict tests pass |
| 3 | Deterministic PDF analysis | Structural measurements and rule tests pass |
| 4 | OCR and visual perception | OCR/region benchmark and fallback tests pass |
| 5 | VLM adapter and routing | Model comparison measured; local fallback works |
| 6 | Document QA rules | TOC, links, figures, margins, headers and layout rules tested |
| 7 | Regression intelligence | Six historical cases covered; version comparison tested |
| 8 | Review and reporting | Evidence-backed reports and review state work |
| 9 | Performance/security/reliability | Resource limits, cancellation, malformed inputs tested |
| 10 | Release qualification | Full suite, benchmark, docs, migration and final report complete |

## Cross-phase execution policy

- Do not wait for routine approvals between phases.
- Run focused tests after each implementation batch.
- Keep independent work parallel only when file ownership and integration boundaries are clear.
- If a dependency is unavailable, isolate it behind an adapter and continue with other work.
- A phase is DONE only when its exit gate is supported by test evidence.
- Use BLOCKED only for genuine external or unresolved prerequisites.
- Record not-applicable work with a reason.

## Programme-level milestones

M1: Baseline established.
M2: Evidence model and verification core operational.
M3: Deterministic and OCR/CV pipelines integrated.
M4: VLM routing and QA rule packs integrated.
M5: Regression/review/reporting complete.
M6: Performance/security/release qualification complete.

## Rollback strategy

- Use Git branches or tagged checkpoints before major schema and persistence changes.
- Keep migrations reversible where feasible.
- Preserve old output adapters until new interfaces are validated.
- Do not delete legacy modules until replacement tests and usage inventory prove safe.
- Document configuration and data migration steps.
