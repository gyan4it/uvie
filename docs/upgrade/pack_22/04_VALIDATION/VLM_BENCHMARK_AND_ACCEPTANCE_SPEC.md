# UVIE 2.2 VLM Benchmark and Acceptance Specification

## Model under test
Only the already configured local Ollama model:
- Tag: `qwen2.5vl:3b`
- Audit-reported quantization: Q4_K_M
- Audit-reported disk size: approximately 3.2 GB
- Verify current model digest and runtime rather than assuming these remain unchanged.

## Test inputs
Priority order:
1. Original Book 1 PDF/page images if present in the repository or explicitly provided.
2. Existing UVIE fixtures with known labels.
3. Synthetic fixtures, explicitly marked SYNTHETIC.

Target page types:
- TOC/simple text.
- Chapter opener.
- Dense text.
- Vector-heavy diagram.
- Raster chart.
- Figure page with caption.
- Table.
- Mixed layout.
- Small labels and node text.

## Repetition
Target at least five repeated calls per representative case if practical. If not practical, use a staged sample and document exact sample size, time and why. Never imply statistical certainty from a few runs.

## Per-run record
- run_id/request_id
- input/document hash and page/region
- original and submitted dimensions
- crop/tiling details
- model tag/digest/quantization
- Ollama/runtime version
- prompt/template version
- inference options and timeout
- start/end/duration
- response received and response length
- terminal outcome code
- structured claim count
- schema-valid claim count
- evidence record count
- fusion status counts
- UVIE process memory
- Ollama process memory
- system available memory
- CPU/GPU provider and utilization if available
- error class and sanitized diagnostic

## Metrics
- inference completion rate
- empty-response rate
- timeout rate
- transport/model/schema failure rates
- structured claim yield
- schema-valid claim rate
- evidence association rate
- repeatability of terminal outcome
- normalized claim consistency (only when comparable)
- latency median and p95 where sample size supports it
- peak memory by process and system
- page/region throughput

Do not calculate precision/recall without labelled ground truth. Do not equate text length with quality. Do not claim a hallucination rate without a defined annotation protocol.

## Required regression cases
1. TOC page: prior VLM called it empty while native extraction reported 24 entries and part labels.
2. Chapter opener: prior VLM missed 23 PDF vector drawings.
3. Title page: prior VLM asserted unrelated margin/table/figure defects.
4. Figure page: prior VLM caption interpretation conflicted with text extraction; visually inspect rather than assuming no visible caption.
5. Back matter: prior VLM asserted figures where none were observed.
6. Copyright page: prior VLM misidentified it as blank TOC.

Exact reproduction requires original audited assets. If absent, mark exact reproduction BLOCKED and use synthetic tests labelled accordingly.

## Acceptance gates
- Empty/None/whitespace/malformed response is never success.
- Every attempt has a request ID and terminal outcome.
- Every valid claim passes schema validation.
- Every claim has provenance and model/prompt/input identity.
- VLM-only claims remain UNVERIFIED.
- No-claims response does not imply absence of content.
- EvidenceFusion receives valid structured claims.
- Structural analysis succeeds when Ollama is unavailable.
- No regression in existing UVIE 2.0 suite/interfaces.
- Full process resource measurement is reported or explicitly marked unavailable.
- Real-model results and synthetic results are kept separate.
