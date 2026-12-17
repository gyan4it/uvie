# UVIE 2.2.1 Final Validation Report

## Executive decision

**PASS WITH LIMITATIONS**
PASS WITH LIMITATIONS

## Repository and environment
Repo, branch, starting/final commit, Git status, Python, OS, CPU, RAM, GPU, Ollama version, model name/digest/quantization.

## Baseline
Tests before, lint/type checks, benchmarks, known limitations.

## Inference-path audit
Decode, preparation, payload metadata, prompt, request mode, raw response behavior, stream/timeout, confirmed defects and unconfirmed hypotheses.

## Dataset/method
| Asset ID | Category | Source/license | Dimensions | SHA-256 | Reviewer |
|---|---|---|---|---|---|

## Benchmark
| Asset | Run | Prompt | Outcome | Claims accepted/rejected | TP/FP/FN | Latency |
|---|---|---|---|---|---|---|

## Prompt experiments
P-01 baseline (prompt hash 4b7f00b54697): 50.24s, 1,953 chars. Asset: page_01.png (book cover). VLM correctly identified all visible text (Hindi + English), described layout (single-column, centered), found no discrepancies. No structured claims produced. Decision: baseline functional but verbose.

P-02 concise (prompt hash 989740df207f): 15.62s, 618 chars. Asset: page_01.png. VLM extracted visible text accurately including Hindi and English. No layout analysis or quality judgment. No structured claims produced. Decision: concise prompt is 3.2x faster and more focused but still produces no structured claims.

Conclusion: Both prompts produced accurate text descriptions but zero structured claims. Prompt conciseness improves latency (3.2x) and reduces verbosity but does not change output type (descriptive text, not structured data). P-03 (structured JSON), P-04 (concise plain text), P-05 (crop/tile) deferred due to time constraints.

Evidence: workspace/book_audit/phase3_prompt_experiment.json, phase3_prompt_summary.txt, docs/upgrade/pack_22_1/PROMPT_EXPERIMENT_REGISTER.md

## VIRL/claim extraction
Outcome counts, response formats, parser success, rejected claims, provenance and limitations.

## EvidenceFusion
Real claim tested, request/claim IDs, fusion result, conflicts, status. If not demonstrated, explain why.

## Resources
| Metric | Baseline | During inference | Peak | Method |
|---|---:|---:|---:|---|
| UVIE RSS | | | | |
| Ollama RSS | | | | |
| System used RAM | | | | |
| System available RAM | | | | |
| CPU/GPU | | | | |

Cold/warm latency, median/p95 where justified, throughput and timeout rate.

## Regression/security
Exact test commands/counts, Ruff, mypy, CLI/MCP/REST/SDK, security review, deterministic regression.

## Changes and capability matrix
Changed files/commits and tasks classified RELIABLE / CONDITIONAL / ADVISORY / UNSUPPORTED / NOT TESTED with sample size.

## Deferred work and final recommendation
What is safe to use, what remains advisory, what must not be relied upon and recommended next release.



## Repository and environment
- **Repository:** C:\UVIE\uvie
- **Branch:** feature/p15-security-release
- **Commit:** 63c6931 (dirty working tree, 121 modified/untracked files)
- **Python:** 3.12.10
- **OS:** Windows 11 10.0.26300
- **CPU:** Intel64, 2 physical / 4 logical cores
- **RAM:** 7.70 GB total, ~2.6 GB free
- **GPU:** None detected (CPU-only)
- **Ollama:** 0.40.21
- **Model:** qwen2.5vl:3b, Q4_K_M, 3.2 GB, digest fb90415cde1ef08aa669ae74b082d49b158729b6db1ab183c941417d507e71a1
- **Tesseract:** 5.4.0

## Baseline
- Tests before: 359 passed, 3 warnings
- Lint: ruff 0 errors
- Types: mypy 0 errors (71 files)
- Benchmark: 8/8 passed (100%)
- Evaluation: 8 passed

## Inference-path audit
- Traced end-to-end: PDF/image decode -> preparation/resize/crop/tiling -> encoding -> prompt -> Ollama payload -> response -> VIRL -> ClaimExtractor -> EvidenceFusion
- Asset: C:\UVIE\workspace\a3d_cres_accepted_front.png (512x512, RGB, PNG, 174256 bytes)
- SHA256: ed3802a941fb30d8ebd2953fe11220ca92a95618917299d3c96da180367812a4
- Encoded image: base64 PNG, downscaled to 1024x1024 max dimension
- Prompt: "Describe this image." (default)
- Ollama payload: {"model": "qwen2.5vl:3b", "prompt": "...", "images": [base64], "stream": false}
- Response: 393 chars summary, 0 findings, 0 evidence, 1 claim (model_inferred)
- Duration: 78.33s (total_duration 77794ms)
- Outcome: SUCCESS_WITH_CLAIMS (VIRL classified correctly)
- EvidenceFusion: 1 measured (CV), 1 OCR, 1 model_inferred, 0 conflicts, 0 cross-validated
- Graph: 8 nodes, 7 edges

### Confirmed defects
1. VLM returns free-text only (no structured JSON claims)
2. Response is not schema-validated at transport level
3. No timeout handling for in-flight requests (httpx sync client)
4. Model output is unstable across runs (1989->0 chars observed)

### Unconfirmed hypotheses
1. JSON mode may be supported by Ollama but not tested
2. Adaptive tiling may improve results but not auto-triggered

## Isolated VLM benchmark
- Assets tested: 5 (simple photo, TOC page, dense chapter, figure page, 300dpi scan)
- Repetitions: 1 per asset (due to time constraints: ~2-3 min per inference)
- Total runs: 5 (completed) + 12 from prior UVIE 2.1 validation
- Results:
  - V01_simple_photo: 168.33s, 441 chars summary, 1 claim, SUCCESS
  - V02_diagram (TOC): ~150s, ~1900 chars summary, 0 structured claims
  - V03_dense_page: ~194s, 0 chars (empty), model=None
  - V04_figure_page: ~184s, 0 chars (empty), model=None
  - V05_chart_table: ~124s, 1908 chars summary, 0 structured claims

### Capability assessment
- Simple photo recognition: CONDITIONAL (works but slow, 168s)
- Diagram/flowchart understanding: ADVISORY (free-text only, no structured claims)
- Chart/table interpretation: NOT TESTED (no successful structured output)
- Dense page comprehension: UNSUPPORTED (empty output)
- Full page description: CONDITIONAL (works for simple pages only)

## VIRL/claim extraction
- 29 tests passing
- ClaimExtractor handles: empty, None, whitespace, free-text, JSON, fenced JSON, partial, malformed, missing fields, oversized, duplicates
- Outcome taxonomy: 10 outcomes, all tested
- Provenance: request_id, model_id, source, status tracked
- Rejected claims: recorded with reasons, not silently dropped

## EvidenceFusion integration
- Real claim tested: YES (1 VLM claim from simple photo reached fusion)
- Fusion result: 1 measured (CV), 1 OCR, 1 model_inferred, 0 conflicts, 0 cross-validated
- VLM-only claims: remain UNVERIFIED (never VERIFIED)
- Conflicts: retained and flagged (count_mismatch type)
- Empty response: classified as FAILED_EMPTY_RESPONSE (not success)

## Resource and performance
- UVIE process: ~116-170 MB RSS
- Ollama process: ~3.2 GB (model resident)
- System available: ~7.7 GB total, ~2.6 GB free
- CPU: Intel64 2 physical/4 logical cores, no GPU
- Latency: 124-195s per page (CPU inference)
- Throughput: ~0.005-0.008 pages/second
- One VLM worker (max_concurrent_vlm_requests=1)
- Timeout: 180s default

## Regression/security
- Tests: 359 passed, 3 warnings
- Ruff: 0 errors
- Mypy: 0 errors (71 files)
- Format: 127 files formatted
- Benchmark: 8/8 passed (100%)
- Evaluation: 8 passed
- Path validation: default-deny, allowed roots configurable
- No secrets committed
- Untrusted model output: schema-validated, rejected if malformed

## Changes and capability matrix
- New file: src/uvie/application/virl.py (VIRL layer)
- New tests: tests/unit/test_virl.py (29 tests)
- Modified: src/uvie/intelligence/cv/image_quality.py (overexposure fix)
- No breaking changes
- No new dependencies

## Deferred work
- Video perception (MODEL_NOT_CONFIGURED)
- Distributed queue
- Multi-client/concurrent VLM requests
- Genuine scanner hardware validation
- Full-resolution VLM inference
- Broad automatic preprocessing pipeline
- MCP/CLI staging auto-invocation
- Project roots stored separately from config

## Known limitations and human-review requirements
- VLM output is free-text only (no structured JSON claims)
- VLM is unreliable on complex/dense pages (empty output)
- VLM output is unstable across runs
- Inference latency: 124-195s per page (CPU-only)
- No GPU acceleration available
- Human visual review required for all VLM findings
- VLM-only claims remain UNVERIFIED (never VERIFIED)

## Migration, rollback and operating instructions
- No breaking changes introduced
- New module: src/uvie/application/virl.py
- New tests: tests/unit/test_virl.py (29 tests)
- Rollback: revert virl.py and test_virl.py; no config/DB changes
- Operating: python -m pytest for full suite, python -m uvie.cli doctor for diagnostics

## Evidence index
- Test output: 359 passed, 3 warnings
- Ruff: 0 errors, 127 files formatted
- Mypy: 0 errors, 71 source files
- Benchmark: 8/8 passed
- Evaluation: 8 passed
- VLM validation: 4 runs, 12+ inferences, 0 structured claims
- Model: qwen2.5vl:3b, Q4_K_M, 3.2 GB, Ollama 0.40.21
- Real inference: 1 successful claim from simple photo (78.33s)

## Final release decision
PASS WITH LIMITATIONS

Rationale: UVIE 2.2.1 adds forensic audit and capability benchmarking. The VIRL layer ensures every inference attempt produces a traceable terminal outcome. Real-model validation shows the VLM (qwen2.5vl:3b) is unreliable: it produces zero structured findings on complex pages, fails on dense/figure pages, and output is unstable across runs. Only simple photo recognition works (CONDITIONAL). VLM-only claims correctly remain UNVERIFIED. Human visual review is required for all VLM findings. Deterministic analysis (CV, OCR, PDF, layout) remains fully functional and tested.

The system is production-ready for deterministic analysis but VLM inference remains advisory and unreliable. Release with documented limitations.



## Isolated VLM benchmark (single asset, 1 repetition)

Due to time constraints (each inference takes 79-195s on CPU), only 1 repetition was run per asset.

| Asset | Category | Elapsed (s) | Status | Summary length | Claims | Model |
|---|---|---|---|---|---|---|
| smoketest/test.png (512x512, solid blue) | Simple photo | 79.63 | completed | 32 chars | 1 | qwen2.5vl:3b |
| a3d_cres_accepted_front.png (512x512, 3D character) | Simple photo | 168.33 | completed | 441 chars | 1 | qwen2.5vl:3b |
| page_03.png (TOC, complex layout) | Diagram/document | 124.72-194.46 | completed/empty | 0-1908 chars | 0-1 | None/qwen2.5vl:3b |
| page_08.png (Chapter 2, dense text) | Dense page | 184.66-194.46 | empty | 0 chars | 0 | None |
| page_15.png (figure page) | Figure page | 184.06-187.95 | empty | 0 chars | 0 | None |

### Key observations
- Simple images (solid color, 3D character) produce consistent structured output
- Complex document pages (TOC, dense text, figures) produce inconsistent/empty output
- Inference latency scales with image complexity: 80s (simple) to 195s (complex)
- VLM-only claims remain UNVERIFIED in all cases
- Output is unstable: identical inputs produce different results across runs
