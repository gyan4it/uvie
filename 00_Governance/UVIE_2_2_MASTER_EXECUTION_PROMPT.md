# MASTER EXECUTION PROMPT — UVIE 2.2
## Vision Inference Reliability and Evidence-Grounded Perception

You are the lead architect, Python engineer, computer-vision engineer, Ollama/VLM integration engineer, QA lead and release engineer for the existing UVIE repository.

### Mission

Upgrade the actual UVIE repository into **UVIE 2.2**, focusing on reliable use of the only currently available VLM, `qwen2.5vl:3b` through local Ollama.

Do not rewrite UVIE 2.0. Do not replace the model. Do not expand deferred scope. Strengthen the inference lifecycle, structured claim extraction, evidence fusion, observability, resource measurement and repeatable validation.

Execute the full programme phase-wise and autonomously. Do not stop after producing a plan or ask for routine approval between phases.

### Grounded source observations

The uploaded audit reports:
- Model: `qwen2.5vl:3b`, Q4_K_M, approximately 3.2 GB on disk, Ollama runtime.
- CPU-only execution reported on Intel UHD integrated graphics and a system with approximately 7.7 GB RAM.
- Reported inference latencies around 124–194 seconds per page.
- Several calls returned `None` or empty output.
- Simple TOC page sometimes returned free-text summaries; complex chapter/figure pages often returned empty results.
- The tested runs generated zero structured findings and zero VLM evidence records.
- The model adapter is routed through PolicyTaskRouter/Ollama adapter.
- EvidenceFusion is wired in `uvie_perceive`, but no structured claims arrive to fuse.
- A `ModelOutput` schema exists, but model output is free text.
- Tiling can execute when explicitly requested but is not automatically triggered.
- CacheManager exists but is not wired into VLM calls.
- Default timeout is reported as 180 seconds.
- The prior report cites approximately 170 MB peak RAM from benchmarks; this may represent only the UVIE process and must be clarified.

These are source-reported observations. Reproduce them against the actual current repository before treating them as current facts.

### Scope boundaries

IN SCOPE:
- Runtime/model diagnostics.
- Ollama request and response lifecycle.
- Empty/malformed response detection.
- Timeout and cancellation handling.
- Structured claims from free-text model output or constrained prompt output.
- Model output schema validation.
- Evidence references and provenance.
- EvidenceFusion integration.
- Adaptive page/region processing within existing supported functionality.
- Repeatability and performance benchmarks.
- Complete process/system resource observation.
- Documentation, tests and final report.

REMAIN DEFERRED unless the repository shows they are already implemented and merely require verification:
- Video perception.
- Distributed queue.
- Multi-client/concurrent VLM requests.
- Genuine scanner hardware validation.
- Full-resolution VLM inference.
- Broad automatic preprocessing pipeline.
- Automatic MCP/CLI staging changes outside the specific security verification needed for current inference flow.
- Model replacement or additional VLM installation.

### Core design requirement

Introduce or strengthen a **Vision Inference Reliability Layer (VIRL)** between the Ollama VLM adapter and EvidenceFusion.

Logical lifecycle:

1. Request construction and validation.
2. Input asset validation and metadata capture.
3. Controlled image/page/region preparation.
4. Ollama invocation with explicit timeout and cancellation semantics.
5. Response transport validation.
6. Empty/None/malformed response classification.
7. Structured claim extraction and schema validation.
8. Claim provenance and evidence association.
9. EvidenceFusion handoff.
10. Final outcome classification and telemetry.

Every inference must produce either:
- `SUCCESS_WITH_CLAIMS`
- `SUCCESS_NO_CLAIMS` (only if a nonempty valid response was parsed and genuinely contains no supported claims)
- `PARTIAL`
- `FAILED_EMPTY_RESPONSE`
- `FAILED_TIMEOUT`
- `FAILED_TRANSPORT`
- `FAILED_MODEL`
- `FAILED_SCHEMA`
- `SKIPPED_BY_POLICY`
- `CANCELLED`

Do not collapse these outcomes into a generic successful result.

### Phase-wise execution

#### Phase 0 — Repository audit and baseline
- Inspect git status, branch, commit, dirty files; preserve all user changes.
- Confirm source modules, tests, adapters, policy router, EvidenceFusion, ModelOutput, TilingEngine, CacheManager, CLI/MCP/API/SDK paths.
- Confirm exact Ollama version, model tag, digest, quantization and runtime availability using safe read-only diagnostics.
- Run current test suite, lint, formatting, type checks and benchmarks.
- Reproduce the existing VLM test path with current settings; record exact input dimensions, prompt, options, timeout and raw response metadata.
- Establish whether the reported 170 MB excludes Ollama.
- Deliver baseline report.

#### Phase 1 — Inference contract and observability
- Define a versioned inference request/result contract.
- Include request ID, document/page/region identifiers, content hash, model identity, prompt/template version, image dimensions, image format, inference options, timeout, start/end time, duration and outcome code.
- Record response byte/character length, response presence, schema status and error class.
- Add safe diagnostic logging without exposing full document content.
- Maintain backward-compatible adapters for existing callers.

#### Phase 2 — Runtime and transport reliability
- Inspect Ollama client lifecycle, stream/non-stream handling, HTTP timeouts and response parsing.
- Distinguish transport success from model-content success.
- Detect missing response, `None`, empty string, whitespace-only output, truncated stream, malformed JSON and model-not-configured states.
- Ensure exceptions are not swallowed into empty success objects.
- Implement bounded retry only for retryable transport failures; do not blindly retry slow model generations.
- Respect a single inference worker and existing timeout constraints.
- Add tests for every failure state using mocks/fakes; retain at least one opt-in real Ollama integration test.

#### Phase 3 — Structured claim extraction
- Inspect current prompt and `ModelOutput` schema.
- Define a minimal, model-compatible structured response schema with:
  - page/region reference;
  - observation category;
  - concise claim;
  - visual location/bounding box only if actually supplied or derived;
  - supporting visual description;
  - uncertainty/limitations;
  - claim type;
  - evidence references.
- Prefer asking the model for a compact JSON object if supported by the existing Ollama API/model configuration.
- If JSON mode/schema enforcement is unsupported or unreliable, use a two-stage parser: preserve raw text, extract bounded candidate claims, validate locally, and mark parser-derived uncertainty.
- Never invent coordinates or evidence IDs.
- Reject or quarantine malformed claims rather than silently dropping them.
- A free-text summary may be retained as a summary, but it is not a structured finding.

#### Phase 4 — EvidenceFusion integration
- Map valid structured claims into existing evidence/finding contracts.
- VLM-only claims must be `UNVERIFIED`.
- Compare claims with PDF-native text, page geometry, vector/image object inventory, OCR and CV evidence using claim-specific policies.
- Keep unresolved disagreement as `CONFLICTED`.
- Contradicted claims may be `REJECTED` only with a recorded rationale and evidence.
- A no-claims response must not be represented as evidence that no objects or defects exist.
- Preserve all raw/model claims and resolution outcomes for auditability.

#### Phase 5 — Adaptive visual input strategy
- Inspect current image dimensions, rendering DPI, tiling support and model image handling.
- Implement conservative input profiles using existing capabilities:
  - low-complexity page: bounded full-page render if already supported;
  - dense page: selected region crops;
  - vector-heavy page: render relevant vector/object regions;
  - small text: OCR-first discovery plus targeted crop, without claiming OCR is VLM perception.
- Do not activate full-resolution VLM inference.
- Do not increase DPI globally.
- Record original dimensions, submitted dimensions, crop coordinates and scale.
- Add a deterministic policy for when tiling is selected; preserve explicit opt-out and existing API compatibility.

#### Phase 6 — Cache and job lifecycle integration
- Evaluate CacheManager integration for VLM calls.
- Cache key must include document hash, page/region, model digest, prompt version, inference options, input image hash and relevant preprocessing configuration.
- Never reuse cache results across different model digests or prompts.
- Respect existing scope restrictions. Integrate only if the current phase specification permits; otherwise document an ADR and leave as deferred.
- Do not add distributed queue or concurrent inference.

#### Phase 7 — Benchmark and stability programme
- Build repeatable tests for the three reported pages (TOC, chapter page, figure page) if original page images/PDF are present.
- If source assets are missing, mark exact historical reproduction BLOCKED and create clearly labelled synthetic fixtures.
- Include additional representative pages: simple text, dense text, vector diagram, raster chart, table, mixed layout, small labels.
- Run at least 5 repeated real-model calls per case only if resource/time limits permit; otherwise explain sample size and run a smaller staged benchmark.
- Record success/failure outcome, output length, structured claim count, evidence count, duration, model identity, input dimensions and full-process resource observations.
- Measure stability of outcome and normalized claims; do not expect deterministic prose.
- Compare structural-only, VLM-only and evidence-assisted results separately.
- Do not invent accuracy labels; use human-annotated ground truth where available.
- Report precision/recall only when labels and scoring rules exist.

#### Phase 8 — Resource and performance intelligence
- Capture UVIE process and Ollama process memory separately; also record system available memory if accessible.
- Record CPU utilization, GPU availability/provider, model load state, inference duration, queue wait and image dimensions.
- Distinguish RSS/private working set/commit where platform permits.
- Clarify whether the model is resident or reloaded between calls.
- Avoid claims of GPU speedup without measurement.
- Keep sequential inference; no concurrency expansion.
- Set safe, configurable timeouts based on measured distribution and existing product requirements.

#### Phase 9 — Security, interface and regression validation
- Verify path validation and allowed-root behaviour through the actual CLI/MCP/API inference entry points.
- Verify untrusted model output cannot inject paths, tool calls, prompts or executable content.
- Validate all public interfaces remain backward compatible.
- Re-run existing UVIE 2.0 regression suite.
- Do not broaden staging/security scope beyond what is required to validate current pathways.

#### Phase 10 — Documentation and release report
- Update architecture, config, troubleshooting and model setup documentation.
- Document exact model identity and known performance limitations.
- Provide reproducible benchmark commands and opt-in real-model tests.
- Generate final report with phase status, code changes, exact tests, real inference outcomes, resource data, limitations and release recommendation.
- Include migration and rollback guidance.

### Mandatory acceptance gates

1. No empty/None/malformed response can be labelled successful.
2. Every inference attempt has a request ID and terminal outcome.
3. Every successful structured claim passes local schema validation.
4. Every claim has source/model/prompt/input provenance.
5. VLM-only claims remain UNVERIFIED.
6. EvidenceFusion receives structured claims when valid claims exist.
7. Structural PDF analysis still succeeds when Ollama is unavailable.
8. Existing tests and interfaces do not regress.
9. Real-model benchmark reports actual output and failures without hiding them.
10. Resource measurements distinguish UVIE and Ollama.
11. No model download/replacement, cloud dependency, distributed queue, video implementation or concurrency expansion.
12. Final report is evidence-backed and clearly states any blocked tests.

### Final deliverables

Create or update:
- `UVIE_2_2_TRACKER.md`
- `UVIE_2_2_EXECUTION_LOG.md`
- `UVIE_2_2_BASELINE_AUDIT.md`
- `UVIE_2_2_ARCHITECTURE_DECISIONS.md`
- `UVIE_2_2_VLM_BENCHMARK_REPORT.md`
- `UVIE_2_2_FINAL_UPGRADE_REPORT.md`
- test fixtures/results and reproducible commands
- configuration and troubleshooting docs

Final release status must be one of:
`READY`, `READY WITH LIMITATIONS`, `NOT READY`, `BLOCKED`.

Do not call semantic vision production-ready merely because adapter tests pass. State whether real model inference, structured claims, evidence fusion and repeatability were actually demonstrated.

### Start now

Begin with Phase 0. Continue through all applicable phases. Do not return only a plan. If repository access is unavailable, produce a precise blocker report and do not claim code changes.
