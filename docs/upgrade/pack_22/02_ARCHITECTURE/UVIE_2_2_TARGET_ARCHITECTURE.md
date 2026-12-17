# UVIE 2.2 Target Architecture

## Purpose
Add a Vision Inference Reliability Layer (VIRL) between the existing VLM adapter/PolicyTaskRouter and EvidenceFusion, while retaining the existing UVIE 2.0 deterministic architecture.

## Logical flow
Input page/image/region
-> request validation and provenance
-> controlled visual preparation
-> Ollama adapter (`qwen2.5vl:3b`)
-> transport/response validation
-> structured claim extraction
-> claim schema validation
-> evidence association
-> EvidenceFusion
-> verified/unverified/conflicted findings and audit outcome.

## VIRL responsibilities
1. Request identity and reproducibility metadata.
2. Input image metadata and content hash.
3. Model identity/digest and runtime metadata.
4. Prompt/template version.
5. Timeout, cancellation and transport lifecycle.
6. Empty/None/truncated/malformed response classification.
7. JSON/claim extraction and schema validation.
8. Claim provenance and uncertainty.
9. Fusion handoff and outcome status.
10. Timings and resource observations.

## Terminal outcome taxonomy
- SUCCESS_WITH_CLAIMS
- SUCCESS_NO_CLAIMS
- PARTIAL
- FAILED_EMPTY_RESPONSE
- FAILED_TIMEOUT
- FAILED_TRANSPORT
- FAILED_MODEL
- FAILED_SCHEMA
- SKIPPED_BY_POLICY
- CANCELLED

`SUCCESS_NO_CLAIMS` is valid only when a nonempty response has been parsed and it genuinely contains no supported claims. It must never mean “the page contains no figures/defects”.

## Claim status and severity
Keep separate:
- verification status: VERIFIED, PROBABLE, UNVERIFIED, CONFLICTED, REJECTED;
- severity: CRITICAL, HIGH, MEDIUM, LOW, INFO;
- confidence: calibrated numeric or explicitly categorical.

VLM-only claims are UNVERIFIED. A claim can become VERIFIED only under a claim-specific policy supported by appropriate independent evidence.

## Resource-aware execution
- One VLM worker by default.
- No concurrency expansion in this programme.
- Bounded page dimensions and crops.
- Adaptive region routing.
- Explicit timeout/cancellation.
- Separate UVIE and Ollama memory measurements.
- Cache keys include input, model digest, prompt version and preprocessing configuration if cache integration is approved.

## Failure isolation
Ollama unavailable, slow, or returning malformed content must not prevent PDF-native text/object/geometry analysis. The overall report must show partial analysis and the VLM failure state.
