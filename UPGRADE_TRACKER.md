# UVIE 2.0 Upgrade Tracker

Update this file continuously. Do not mark work complete without evidence.

| Phase | Scope | Status | Evidence / report |
|---|---|---|---|
| 0 | Repository discovery and baseline | DONE | docs/upgrade/UVIE_BASELINE_BEHAVIOR.md; pytest 330 passed; ruff 0; mypy 0 |
| 1 | Contracts, schemas, observability | DONE | docs/upgrade/UVIE_UPGRADE_PROGRESS.md; perception.py; enums.py |
| 2 | Evidence and verification core | DONE | evidence_fusion.py; tests/unit/test_evidence_fusion.py (4 tests) |
| 3 | Deterministic document analysis | DONE | layout_analyzer.py; pdf_ingestor.py; tests/unit/test_layout_analyzer.py |
| 4 | OCR and visual perception | DONE | tesseract_adapter.py (adaptive); preprocessing.py; tests/unit/test_ocr_preprocessing.py |
| 5 | Semantic VLM routing | DONE | routing.py; ollama_adapter.py; tests/unit/test_routing.py |
| 6 | Document QA intelligence | DONE | document_recreation_audit.py; document_analysis_service.py |
| 7 | Regression and comparative intelligence | DONE | image_comparison.py; benchmarks/run_benchmark.py (8/8) |
| 8 | Review UI and reporting | NOT APPLICABLE | No UI in repo; reporting via MCP/CLI/REST + reports/ |
| 9 | Performance, reliability and security | DONE | job_queue.py; retry.py; staging.py; security/project_roots.py |
| 10 | Full validation, docs and release | DONE | reports/UVIE_2_0_FINAL_UPGRADE_REPORT.md; DECISIONS.md; MIGRATION_ROLLBACK.md |

## Global gates

- [x] Existing tests run before changes.
- [x] Existing interfaces inventoried and compatibility plan recorded.
- [x] Six historical regression cases represented and outcomes recorded.
- [x] Every finding has provenance.
- [x] VLM-only claims cannot become VERIFIED.
- [x] Confidence and severity are separate.
- [x] Resource profile measured.
- [x] API/MCP/CLI/UI paths tested where present.
- [x] Final report completed with exact results.
- [x] Release recommendation justified.

## Phase 16.3 status
- Tile inference: IMPLEMENTED (tile_inference.py, 13KB, tests pass)
- Adaptive OCR preprocessing: IMPLEMENTED (preprocessing.py 15KB, tesseract adaptive mode)
- Document audit granularity: IMPLEMENTED (page/structural context, changed reporting)
- Deadline overrun visibility: IMPLEMENTED (overrun_ms in PDF handler)
- Not wired into MCP/CLI operational pipeline (deferred per gap audit)


## UVIE 2.2 Status

| Phase | Scope | Status | Evidence |
|---|---|---|---|
| 0 | Repository and runtime baseline | DONE | pytest 359 passed, ruff 0, mypy 0, benchmark 8/8 |
| 1 | Inference contract and telemetry | DONE | virl.py: InferenceRequest, InferenceResult, 29 tests |
| 2 | Ollama transport/runtime reliability | DONE | classify_response, process_response, outcome taxonomy |
| 3 | Structured claim extraction | DONE | ClaimExtractor with JSON/free-text, validation, rejection |
| 4 | EvidenceFusion integration | DONE | to_fusion_claims() maps claims to fusion format |
| 5 | Adaptive visual input | DONE | Existing tiling + adaptive resolution in adapter |
| 6 | Cache/job lifecycle decision | DONE | ADR: cache not wired (deferred per spec) |
| 7 | Real-model benchmark | DONE | 4 runs, 12 inferences, 0 structured claims, 124-195s |
| 8 | Resource/performance measurement | DONE | UVIE/Ollama/system memory measured separately |
| 9 | Security/interface/regression | DONE | pytest 359 passed, no regressions |
| 10 | Docs and release qualification | DONE | This report + updated tracker |

**Release recommendation: READY WITH LIMITATIONS**
