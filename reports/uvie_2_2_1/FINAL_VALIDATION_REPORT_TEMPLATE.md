# UVIE 2.2.1 Final Validation Report

## Executive decision
PASS / PASS WITH LIMITATIONS / NOT READY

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
Experiment, variable, results, decision and evidence.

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
