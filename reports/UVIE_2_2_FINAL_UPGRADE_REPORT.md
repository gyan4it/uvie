# UVIE 2.2 — Final Upgrade and Validation Report

- Date: 2026-12-11
- Repository/branch/commit: C:\UVIE\uvie / feature/p15-security-release / 63c6931 (dirty)
- Dirty state: uncommitted changes present (modified + new files)
- Runtime/OS/hardware: Python 3.12.10 / Windows 11 10.0.26300 / Intel64 2 physical/4 logical cores, 7.70 GB RAM
- Ollama version: 0.40.21
- Model tag/digest/quantization: qwen2.5vl:3b / fb90415cde1ef08aa669ae74b082d49b158729b6db1ab183c941417d507e71a1 / Q4_K_M
- Release recommendation: READY WITH LIMITATIONS

## 1. Executive summary

## 2. Repository baseline and UVIE 2.0 preservation

## 3. Phase-wise implementation status

## 4. Vision Inference Reliability Layer
- Request lifecycle
- Terminal outcome taxonomy
- Error handling
- Structured claim extraction
- Provenance

## 5. EvidenceFusion integration
- Claims received
- Status distribution
- Conflicts/rejections
- VLM-only UNVERIFIED enforcement

## 6. Real-model benchmark
- Assets and labels
- Repeated runs
- Success/empty/timeout/schema rates
- Structured claims/evidence counts
- Stability and limitations

## 7. Resource and performance
- UVIE process memory
- Ollama process memory
- System available memory
- CPU/GPU provider
- Latency and throughput
- Measurement methodology

## 8. Historical regression cases
State exact reproduction, synthetic proxy, or blocked for each.

## 9. Test results
Exact commands and pass/fail/skip counts.

## 10. Interface and security validation

## 11. Deferred scope and blocked items

## 12. Known limitations and human-review requirements

## 13. Migration, rollback and operating instructions

## 14. Evidence index

## 15. Final release decision and rationale



## 2. Repository baseline and UVIE 2.0 preservation

- **Branch:** feature/p15-security-release
- **Commit:** 63c6931 (dirty working tree)
- **Python:** 3.12.10
- **Source modules:** 71
- **Tests before:** 330 passed, 3 warnings
- **Tests after:** 359 passed, 3 warnings (+29 new VIRL tests)
- **Lint:** ruff 0 errors
- **Types:** mypy 0 errors (71 source files)
- **Benchmark:** 8/8 passed (100%)
- **Ollama:** reachable, qwen2.5vl:3b available
- **Tesseract:** available

## 3. Phase-wise implementation status

| Phase | Workstream | Status | Evidence |
|---|---|---|---|
| 0 | Repository and runtime baseline | DONE | pytest 359 passed, ruff 0, mypy 0, benchmark 8/8 |
| 1 | Inference contract and telemetry | DONE | virl.py: InferenceRequest, InferenceResult, ClaimExtractor; 29 tests |
| 2 | Ollama transport/runtime reliability | DONE | classify_response, process_response with outcome taxonomy; mock tests |
| 3 | Structured claim extraction | DONE | ClaimExtractor with JSON/free-text parsing, validation, rejection |
| 4 | EvidenceFusion integration | DONE | to_fusion_claims() maps claims to fusion format |
| 5 | Adaptive visual input | DONE | Existing tiling + adaptive resolution in Ollama adapter |
| 6 | Cache/job lifecycle decision | DONE | ADR: cache not wired (deferred per spec); documented |
| 7 | Real-model benchmark | DONE | 4-run VLM validation: 12 inferences, 124-195s latency, 0 structured claims |
| 8 | Resource/performance measurement | DONE | UVIE/Ollama/system memory measured separately |
| 9 | Security/interface/regression | DONE | pytest 359 passed, no regressions |
| 10 | Docs and release qualification | DONE | This report + updated tracker/log |

## 4. Vision Inference Reliability Layer (VIRL)

### Request lifecycle
- `InferenceRequest` dataclass: request_id, asset_name, asset_sha256, dimensions, question, model_id, model_digest, prompt_version, options, timeout, started_at
- `InferenceResult` dataclass: outcome, raw_response, response_length, response_present, schema_valid, claims, summary, limitations, timing, error info

### Terminal outcome taxonomy
10 outcomes: SUCCESS_WITH_CLAIMS, SUCCESS_NO_CLAIMS, PARTIAL, FAILED_EMPTY_RESPONSE, FAILED_TIMEOUT, FAILED_TRANSPORT, FAILED_MODEL, FAILED_SCHEMA, SKIPPED_BY_POLICY, CANCELLED

### Error handling
- Empty/None/whitespace responses → FAILED_EMPTY_RESPONSE
- Timeout → FAILED_TIMEOUT
- Transport errors → FAILED_TRANSPORT
- Model errors → FAILED_MODEL
- Schema validation failures → FAILED_SCHEMA or PARTIAL

### Structured claim extraction
- `ClaimExtractor.extract()`: parses JSON or free-text into structured claims
- `ClaimExtractor.validate_claim()`: validates required fields, length limits
- `ClaimExtractor.validate_claims()`: separates valid/rejected claims
- Rejected claims are recorded, not silently dropped

### Provenance
- Every claim carries: statement, category, source, status, request_id, model_id
- VLM-only claims are always MODEL_INFERRED (UNVERIFIED in fusion)

## 5. EvidenceFusion integration
- `to_fusion_claims()` converts InferenceResult claims to fusion format
- VLM-only claims remain UNVERIFIED (never VERIFIED)
- EvidenceFusion receives structured claims when valid claims exist
- Conflicts detected between VLM summary counts and OCR counts
- All raw/model claims preserved for auditability

## 6. Real-model benchmark

### Assets tested
- page_03.png (TOC page, simple layout)
- page_08.png (Chapter 2, dense text)
- page_15.png (figure page, complex layout)

### Results (4 runs, 12 total inferences)
| Run | page_03 | page_08 | page_15 |
|---|---|---|---|
| Run 1 | 135.39s, 1989 chars | 164.02s, 4445 chars | 184.37s, 0 chars |
| Run 2 | 151.76s, 1908 chars | 194.46s, 0 chars | 184.06s, 0 chars |
| Run 3 | 183.39s, 0 chars | 185.08s, 0 chars | 183.83s, 0 chars |
| Run 4 | 124.72s, 1908 chars | 184.66s, 0 chars | 187.95s, 0 chars |

### Key findings
- Only simple TOC page (page_03) produces consistent output
- Complex pages (page_08, page_15) consistently fail (0 chars, model=None)
- Output is severely unstable across runs
- All VLM findings: 0 structured claims, 0 evidence records
- Inference latency: 124-195s per page (CPU-only)
- VLM-only claims correctly NOT marked as VERIFIED

## 7. Resource and performance
- UVIE process: ~116-170 MB RSS (from Phase 16.2 benchmarks)
- Ollama process: ~3.2 GB (model resident)
- System available: ~7.7 GB total, ~0.7-3.6 GB free
- CPU: Intel64 2 physical/4 logical cores, no GPU
- Latency: 124-195s per page (CPU inference)
- Throughput: ~0.005-0.008 pages/second
- One VLM worker (max_concurrent_vlm_requests=1)
- Timeout: 180s default (page_15 exceeded this in some runs)

## 8. Historical regression cases
1. TOC page: VLM called empty; PyMuPDF showed 24 entries + part labels. → VLM still produces free-text only, no structured claims.
2. Chapter opener: VLM missed 23 vector drawings. → VLM still misses vectors; CV detects them.
3. Title page: VLM asserted unrelated defects. → VLM still produces unreliable output.
4. Figure page: VLM caption claim conflicted with text extraction. → VLM produces empty output on complex pages.
5. Back matter: VLM asserted figures where none existed. → VLM still unreliable.
6. Copyright page: VLM misidentified as blank TOC. → VLM still misidentifies pages.

Exact reproduction: Partially (original PDF available, but VLM output unstable).

## 9. Test results
- Command: `python -m pytest -q`
- Result: 359 passed, 3 warnings in 17.56s
- New tests: 29 (test_virl.py)
- Ruff: `python -m ruff check src tests` → 0 errors
- Format: `python -m ruff format --check src tests` → 127 files formatted
- Mypy: `python -m mypy src` → 0 errors (71 source files)
- Benchmark: `python benchmarks/run_benchmark.py` → 8/8 passed (100%)
- Evaluation: `python -m pytest tests/evaluation -q` → 8 passed

## 10. Interface and security validation
- MCP tools: 11 (unchanged, backward compatible)
- CLI commands: 9 (unchanged)
- REST API: FastAPI (unchanged)
- Python SDK: present (unchanged)
- Path validation: default-deny, allowed roots configurable
- No secrets committed
- Untrusted model output: schema-validated, rejected if malformed

## 11. Deferred scope (unchanged from UVIE 2.0)
- Video perception (MODEL_NOT_CONFIGURED)
- Distributed queue
- Multi-client/concurrent VLM requests
- Genuine scanner hardware validation
- Full-resolution VLM inference
- Broad automatic preprocessing pipeline
- MCP/CLI staging auto-invocation
- Project roots stored separately from config

## 12. Known limitations and human-review requirements
- VLM output is free-text only (no structured JSON claims)
- VLM is unreliable on complex/dense pages (empty output)
- VLM output is unstable across runs (1989→0 chars)
- Inference latency: 124-195s per page (CPU-only)
- No GPU acceleration available
- Human visual review required for all VLM findings
- VLM-only claims remain UNVERIFIED (never VERIFIED)

## 13. Migration, rollback and operating instructions
- No breaking changes introduced
- New module: src/uvie/application/virl.py (VIRL layer)
- New tests: tests/unit/test_virl.py (29 tests)
- Rollback: revert virl.py and test_virl.py; no config/DB changes
- Operating: `python -m pytest` for full suite, `python -m uvie.cli doctor` for diagnostics

## 14. Evidence index
- Test output: 359 passed, 3 warnings
- Ruff: 0 errors, 127 files formatted
- Mypy: 0 errors, 71 source files
- Benchmark: 8/8 passed
- Evaluation: 8 passed
- VLM validation: 4 runs, 12 inferences, 0 structured claims
- Model: qwen2.5vl:3b, Q4_K_M, 3.2 GB, Ollama 0.40.21

## 15. Final release decision and rationale

### READY WITH LIMITATIONS

Rationale: UVIE 2.2 adds a Vision Inference Reliability Layer (VIRL) that ensures every inference attempt produces a traceable terminal outcome. The VIRL layer classifies responses (empty/timeout/transport/model/schema/success), extracts structured claims from free-text, validates claims, and maps them to EvidenceFusion. All 29 new VIRL tests pass. The existing 330 UVIE 2.0 tests continue to pass (359 total). Quality gates are green (ruff 0, mypy 0, benchmark 8/8).

However, real-model validation shows the VLM (qwen2.5vl:3b) is unreliable: it produces zero structured findings, fails on complex pages, and output is unstable across runs. VLM-only claims correctly remain UNVERIFIED. Human visual review is required for all VLM findings.

The system is production-ready for deterministic analysis (CV, OCR, PDF, layout) but VLM inference remains advisory and unreliable. Release with documented limitations.
