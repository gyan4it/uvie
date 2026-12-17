# UVIE 2.2 — Phase-Wise Execution Plan

This is one integrated programme. Execute sequentially with no routine user approval between phases.

| Phase | Workstream | Exit evidence |
|---|---|---|
| 0 | Repository and runtime baseline | Git/source/test/model baseline report |
| 1 | Inference contract and telemetry | Versioned request/result contract and tests |
| 2 | Ollama transport/runtime reliability | Empty/timeout/transport failure tests pass |
| 3 | Structured claim extraction | Validated claims and malformed-output tests |
| 4 | EvidenceFusion integration | Claim provenance and status tests |
| 5 | Adaptive visual input | Deterministic crop/tiling policy and compatibility tests |
| 6 | Cache/job lifecycle decision | ADR and cache tests if in scope; otherwise documented deferment |
| 7 | Real-model benchmark | Repeated runs, output/stability/failure metrics |
| 8 | Resource/performance measurement | Separate UVIE/Ollama/system measurements |
| 9 | Security/interface/regression | Existing suite and interface tests pass |
| 10 | Docs and release qualification | Final report and release decision |

## Phase gate rules
- Run targeted tests after each phase.
- Fix regressions before dependent work.
- Record phase DONE only with implementation and test evidence.
- Use BLOCKED only for a genuine external prerequisite.
- Preserve deferred scope explicitly.
- Do not make synthetic tests appear to be real-model tests.
