# UVIE-RP-01: Custom VLM Feasibility — Generation 2 Research

Prompt ID: UVIE-RP-01
Phase: Generation 2 Research
Status: In Progress
Date: 2026-10-30

## 1. Objective

Evaluate whether UVIE Generation 1 should be extended with a specialised
custom vision-language model (VLM), or whether adapting an existing
pretrained VLM behind the replaceable `VisionModelAdapter` interface is
sufficient. No training is performed in this phase; only feasibility,
benchmark planning, encoder/backbone comparison, licensing, and compute
assessment are in scope.

Per ADR-004 (Generation 1 uses pretrained models), no foundation VLM is
trained from random initialisation in this project. Per ADR-005 (model
adapters are replaceable), any custom model must fit behind the same
`VisionModelAdapter` port.

Per the Research Gate (phase plan §5), Generation 2 begins only after the
1.0 baseline and benchmark report are approved.

## 2. Prerequisites (verified)

- Generation 1 phases P00–P15 complete; quality gates green (ruff, mypy,
  pytest 139 passed).
- `docs/MANIFEST.md`, `docs/LIMITATIONS.md`, `docs/INSTALL.md`,
  `docs/TROUBLESHOOTING.md`, `docs/RELEASE_NOTES.md` authored.
- Benchmark report template at `benchmarks/report_template.md`.
- Evaluation harness at `src/uvie/evaluation/` with deterministic metric
  tests (colour, layout, pixel, latency, peak RAM).

## 3. Generation 1 underperformance analysis

No VLM is configured (`UVIE_OLLAMA_MODEL_ID=CONFIGURE_AFTER_BENCHMARK`),
so all semantic VLM-backed tasks return `MODEL_NOT_CONFIGURED`. The
following task areas cannot be evaluated end-to-end until a VLM is
benchmarked and pinned:

| Task area | Gen 1 capability | Limitation |
|-----------|-----------------|------------|
| `image.analyze` | VLM-backed semantic image Q&A | No model configured; returns MODEL_NOT_CONFIGURED |
| `visual_question` | Grounded visual Q&A with evidence | No model configured |
| `video.analyze` | Sampled-frame video Q&A with timeline | No model configured; sparse sampling only |
| `document.analyze` | OCR text + region boxes | Tesseract adapter present; engine not benchmarked |

Deterministic tasks (colour, layout, pixel metrics) are fully implemented
and tested without a model.

### Identified target tasks for custom VLM improvement

1. **Semantic image understanding** — describing UI alignment problems,
   charts, diagrams, and screenshots where a pretrained VLM may lack
   domain-specific visual vocabulary.
2. **Grounded visual Q&A** — questions requiring precise spatial reasoning
   (e.g. "is the button aligned with the header?") where generic VLMs
   hallucinate bounding boxes.
3. **Video temporal reasoning** — event sequencing and scene-change
   understanding beyond sparse frame sampling (Gen 1 explicitly does not
   claim continuous perception).
4. **Document layout + OCR fusion** — combining OCR text with layout
   geometry for form/table understanding where Tesseract + OpenCV
   contours may be insufficient.

## 4. Benchmark and data plan

### 4.1 Benchmark design

A versioned evaluation set must be built before any model comparison.
Per SRS FR-020 and NFR-010, the benchmark records dependency versions,
model identifiers, runtime versions, and evaluation settings.

**Benchmark categories:**

| Category | Metric | Source |
|----------|--------|--------|
| Colour accuracy | RGB distance, mean distance | Synthetic solid/quadrant fixtures |
| Layout box accuracy | IoU, mean IoU | Synthetic rectangle fixtures |
| OCR quality | Character error rate, word accuracy | Licensed document test set |
| Semantic accuracy | Human-rated correctness, grounding precision | Curated image-QA pairs |
| Video timestamp error | Frame timestamp deviation | Known test clip |
| Latency | Peak RAM, cold/warm inference ms | Local workstation benchmark |

**Thresholds:** Established from baseline data, not invented targets
(per UVIE-SP-14 acceptance criteria).

### 4.2 Data plan

| Element | Requirement | Status |
|---------|-------------|--------|
| Dataset registry | Provenance, source, licence, acquisition date | Not started |
| Licence review | No unlicensed data scraped or redistributed | Required before use |
| Deduplication | Train/val/test splits with contamination checks | Required |
| Personal/sensitive data | Assessment and removal | Required |
| Retention/deletion | Documented rules | Required |

No dataset files are committed to Git (per .gitignore and ADR-001). Only
manifests and references are tracked.

## 5. Candidate vision encoder comparison

| Encoder | Architecture | Licence | Compute (VRAM) | Compatibility | Notes |
|---------|-------------|---------|----------------|---------------|-------|
| SigLIP-so400m | Vision transformer | Apache-2.0 | ~1.5 GB | ONNX/Transformers | Strong zero-shot, good for alignment |
| CLIP-ViT-B/32 | Vision transformer | MIT | ~0.5 GB | ONNX/Transformers | Widely supported, smaller |
| DINOv2-ViT-B/14 | Vision transformer | Apache-2.0 | ~1.2 GB | Transformers | Strong features, no text alignment |
| EVA-CLIP | Vision transformer | Apache-2.0 | ~2 GB | Transformers | Stronger than CLIP, larger |
| Qwen2.5-VL vision encoder | Vision transformer | Apache-2.0 (Qwen) | ~3 GB | Transformers | Multimodal-native, aligned |

### Selection criteria

- **Licence:** Must permit fine-tuning and distribution (Apache-2.0 or MIT preferred).
- **Compute:** Must fit within 16 GB workstation with headroom for language backbone.
- **Compatibility:** Must work with the `VisionModelAdapter` port; no vendor SDK leaks into domain code.
- **Alignment:** Encoder must already be aligned to a language backbone or have a compatible projector path.

## 6. Candidate language backbone comparison

| Backbone | Architecture | Licence | Compute (VRAM) | Context | Notes |
|----------|-------------|---------|----------------|---------|-------|
| Phi-3.5-mini | Transformer decoder | MIT | ~2 GB | 128K | Small, strong reasoning |
| Qwen2.5-1.5B | Transformer decoder | Apache-2.0 | ~1.5 GB | 32K | Multimodal-native family |
| Llama-3.2-1B | Transformer decoder | Llama 3.2 | ~1 GB | 128K | Restrictive licence |
| Gemma-2-2B | Transformer decoder | Gemma terms | ~2 GB | 8K | Google terms |

### Selection criteria

- **Licence:** Must permit fine-tuning and commercial use.
- **Compute:** Combined encoder + backbone + projector must fit 16 GB.
- **Tokeniser compatibility:** Must align with encoder feature dimensions.
- **Multimodal readiness:** Qwen2.5 family is multimodal-native, simplifying projector design.

## 7. Compute requirements (16 GB workstation target)

| Component | Estimated VRAM | Combined (encoder+backbone) |
|-----------|---------------|------------------------------|
| SigLIP-so400m + Phi-3.5-mini | ~3.5 GB | Fits with headroom |
| CLIP-ViT-B/32 + Llama-3.2-1B | ~1.5 GB | Fits comfortably |
| Qwen2.5-VL vision + Qwen2.5-1.5B | ~4.5 GB | Fits with headroom |
| EVA-CLIP + Gemma-2-2B | ~4 GB | Fits with headroom |

**Constraint:** Default to one VLM inference at a time (per §11 of
architecture baseline). Bounded image sizes and video frame sampling
required. Low-memory profile supported.

## 8. Recommendation

### Preferred approach: Adapt an existing pretrained VLM

**Do not train a foundation VLM from scratch** (ADR-004). Instead:

1. **Pin a compact multimodal VLM** (e.g. Qwen2.5-VL 3B or equivalent)
   after memory/latency/licence benchmarking on the 16 GB workstation.
2. **Wrap it behind `VisionModelAdapter`** (OLLama or Transformers adapter),
   keeping model-specific code inside the adapter.
3. **Evaluate against Gen 1 baseline** using the benchmark from §4.
4. **Only if baseline shows a measurable gap** on target tasks (§3), proceed
   to projector/alignment experiments (UVIE-RP-02).

### Conditions for proceeding to training (UVIE-RP-02+)

- A benchmark demonstrates Gen 1 underperforms on target tasks.
- Dataset source, licence, and provenance are approved (UVIE-RP-03).
- Compute plan fits within 16 GB workstation constraints.
- No training until data and compute plan is explicitly approved (phase
  plan §4, UVIE-RP-01).

## 9. Next steps (UVIE-RP-01 deliverables)

- [ ] Select and benchmark one compact VLM on the 16 GB workstation.
- [ ] Record model ID, runtime, quantisation, licence, and limitations in
  `docs/MANIFEST.md`.
- [ ] Build versioned evaluation set with licence/provenance records.
- [ ] Establish metric thresholds from baseline data.
- [ ] Document recommendation: adapt existing VLM vs train alignment.
- [ ] Obtain approval before any training (UVIE-RP-02 gate).

## 10. Open decisions

- Which compact VLM to pin (e.g. Qwen2.5-VL 3B) after benchmarking.
- OCR engine selection after licence review and local benchmarking
  (ADR-005).
- Whether to proceed to projector/alignment experiments depends on
  benchmark results showing a measurable Gen 1 gap.
