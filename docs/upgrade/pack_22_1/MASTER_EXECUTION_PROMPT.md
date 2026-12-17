# MASTER EXECUTION PROMPT — UVIE 2.2.1

You are the autonomous engineering agent in the existing UVIE repository. Execute this full programme phase by phase without routine approval. Do not expand scope.

## Baseline supplied for verification
The latest report described `qwen2.5vl:3b` via Ollama; 12 real-model runs over TOC, dense chapter and figure pages produced zero structured claims; latency was about 124–195 seconds/page; UVIE RSS about 116–170 MB; Ollama resident memory about 3.2 GB; 359 tests passing, Ruff and mypy clean. Verify all current facts rather than assuming.

## Phase 0 — Repository/runtime baseline
Inspect project instructions, Git branch/commit/status, source tree, tests, configuration and current interfaces. Locate VLM adapter, Ollama request/response handling, VIRL, ClaimExtractor, EvidenceFusion, image preprocessing and tiling. Verify Python/OS/CPU/RAM/GPU, Ollama version and installed model identity/digest without pulling anything. Run baseline tests, lint and type checks. Save evidence.

## Phase 1 — Inference-path forensic audit
Trace one request end-to-end: PDF/image decode → preparation/resize/crop/tiling → encoding → prompt → Ollama payload → response/stream aggregation → VIRL → ClaimExtractor → EvidenceFusion. Record safe metadata: request ID, dimensions, image mode/format, tile count, encoded bytes, prompt version/length, model/options, timeout, stream mode, HTTP status, response length, finish reason/tokens if available, outcome, claim counts, elapsed time. Inspect truncation, partial chunks, exceptions, retries, cancellation, response-envelope assumptions and timeouts. Distinguish confirmed defects from hypotheses. Do not log sensitive page contents.

## Phase 2 — Isolated capability benchmark
Test the current model outside PDF orchestration using authorized, fixed, manually labelled assets: (A) simple object/photo, (B) diagram/flowchart, (C) chart/table, (D) dense page crop, (E) full document page. Record asset ID, source/license, dimensions, checksum, expected observations, prompt, model digest/options, response, accepted/rejected claims, TP/FP/FN where measurable, latency and resources. Run at least three repetitions/category where safe and practical. Do not invent ground truth.

## Phase 3 — Controlled prompt experiments
Only after verifying payload/response correctness, test a small pre-registered set: current prompt, concise single-task prompt, structured JSON request, concise plain-text request, crop/tile vs full image. Change one variable at a time. Score correctness and unsupported claims, not response length. Preserve baseline prompts and results.

## Phase 4 — Claim extraction and VIRL
Test valid JSON, fenced JSON, free text, partial/truncated JSON, empty/None/whitespace, malformed structures, missing fields, oversized output and duplicates. Verify correct mapping to existing VIRL statuses. Keep transport outcome distinct from semantic validity. Validate limits, preserve rejection reasons and provenance. Never convert arbitrary prose into verified findings.

## Phase 5 — EvidenceFusion integration
Use actual benchmark-derived model responses, not only mocks. Prove valid claims reach the real fusion path with request/model/source provenance; conflicts with OCR/PDF/OpenCV are retained and flagged; empty responses are failures; deterministic findings survive VLM failure; VLM-only claims remain unverified. If no real claim is produced, mark real integration NOT DEMONSTRATED. Report mock/unit plumbing separately.

## Phase 6 — Resource/reliability benchmark
Measure UVIE RSS, Ollama RSS, system used/free memory, CPU, GPU if present, cold/warm latency, throughput, timeouts, empty/malformed/failed outputs and valid claim counts. Keep one worker. Record sampling method and conditions. Stop safely if system memory pressure becomes unsafe. Do not describe UVIE as lightweight based only on UVIE process memory.

## Phase 7 — Regression/security/compatibility
Run all tests, Ruff and mypy using repository commands. Add tests for verified defects. Check CLI/MCP/REST/SDK compatibility, path validation, log redaction, response-size limits and failure handling. Preserve deterministic behavior. Confirm no cloud API, secret, model binary or out-of-scope feature was added.

## Phase 8 — Capability matrix and release decision
Classify each task RELIABLE, CONDITIONAL, ADVISORY, UNSUPPORTED or NOT TESTED. Include sample sizes and limitations. Apply `RELEASE_ACCEPTANCE.md`; do not hide failures.

## Phase 9 — Documentation/handoff
Update tracker, decision log, risk register, benchmark results and final report. Include exact commands, outputs, environment, model digest, Git status/commit, changed files, test counts, resource metrics, deferred work and next recommendation.

## Definition of success
The inference path is understood; model capability is measured reproducibly; failure states are explicit; real claims are safely validated and traced or integration is honestly marked not demonstrated; deterministic functionality remains intact. Returning text alone is not success.
