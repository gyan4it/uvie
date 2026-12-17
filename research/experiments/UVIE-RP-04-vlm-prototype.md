# UVIE-RP-04: Specialised UVIE VLM Prototype — Generation 2 Research

Prompt ID: UVIE-RP-04
Phase: Generation 2 Research
Status: In Progress
Date: 2026-10-30

## 1. Objective

Train or fine-tune only the approved components on the approved dataset.
Evaluate against the Generation 1 baseline. Publish a model card with
intended use, limitations, dataset provenance, compute, licence and
benchmark results. Keep the model behind the same UVIE adapter interface.

Per ADR-004, no foundation VLM is trained from scratch. Fine-tuning only
adapts approved components (e.g. projector, alignment layers) on approved
data.

Per ADR-005, the fine-tuned model must fit behind the `VisionModelAdapter`
port — application services never import vendor SDKs directly.

Per UVIE-RP-01/02/03 gate conditions, no training proceeds without explicit
user approval, an approved dataset, and a compute plan fitting the 16 GB
workstation.

## 2. Prerequisites (verified)

- UVIE-RP-01 Custom VLM Feasibility complete and approved.
- UVIE-RP-02 Encoder and Alignment Experiments complete and approved.
- UVIE-RP-03 Dataset and Fine-tuning Pipeline complete and approved.
- Generation 1 phases P00–P15 complete; quality gates green.
- `research/experiments/UVIE-RP-03-dataset-finetune.md` documents pipeline
  design, compute constraints (~5.5 GB peak VRAM), and gate conditions.

## 3. Training protocol

### 3.1 Approved components for fine-tuning

| Component | Trainable | Frozen | Rationale |
|-----------|-----------|--------|-----------|
| Vision encoder | No | Yes | Pretrained features sufficient |
| Language backbone | No | Yes | Pretrained language sufficient |
| Projector / alignment layers | Yes | No | Domain-specific vision-language alignment |
| Token embeddings (new tokens) | Yes | No | If new visual tokens introduced |

### 3.2 Training configuration

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| Learning rate | 1.0e-4 | Standard for projector fine-tuning |
| Batch size | 4 | Fits 16 GB workstation |
| Epochs | 3 | Sufficient for projector convergence |
| Warmup steps | 100 | Stable start |
| Weight decay | 0.01 | Regularisation |
| Mixed precision | fp16/bf16 | Memory efficiency |
| Gradient accumulation | 1 | No accumulation needed |
| Seed | 42 | Reproducibility |
| Device | cuda | GPU training |

### 3.3 Checkpoint management

| Aspect | Policy |
|--------|--------|
| Save frequency | Every epoch |
| Max checkpoints | 3 (latest + best val_loss + best val_accuracy) |
| Checkpoint contents | Projector weights, optimizer state, epoch, metrics |
| Storage | `research/experiments/checkpoints/` (not committed to Git) |
| Resume | From latest checkpoint |

## 4. Evaluation protocol

### 4.1 Generation 1 baseline comparison

| Metric | Gen 1 baseline | Fine-tuned prototype | Improvement threshold |
|--------|---------------|---------------------|----------------------|
| Semantic accuracy | Human-rated | Human-rated | +10% relative |
| Grounding precision | % correct boxes | % correct boxes | +15% relative |
| Colour error | Mean RGB distance | Mean RGB distance | No regression |
| Layout IoU | Mean IoU | Mean IoU | No regression |
| Latency (ms) | Per image | Per image | No regression >20% |
| Peak RAM (MB) | Measured | Measured | No regression >20% |

### 4.2 Evaluation categories

| Category | Metric | Dataset |
|----------|--------|---------|
| Semantic accuracy | Human-rated correctness | Curated image-QA pairs |
| Grounding precision | Bounding box accuracy | Grounded QA with boxes |
| Colour accuracy | RGB distance, mean distance | Synthetic fixtures |
| Layout accuracy | IoU, mean IoU | Rectangle fixtures |
| Video timestamp error | Frame timestamp deviation | Known test clip |
| Latency | Cold/warm inference ms | Local workstation |
| Peak RAM | Peak RSS MB | Local workstation |

### 4.3 Statistical significance

- Minimum 100 evaluation examples per category
- 95% confidence intervals on all metrics
- Paired t-test for Gen 1 vs fine-tuned comparison
- p < 0.05 required for claimed improvement

## 5. Model card template

The model card must be published at `research/model_cards/UVIE-VLM-v1.md` and include:

### 5.1 Model details

| Field | Description |
|-------|-------------|
| Model name | UVIE-VLM-v1 |
| Version | 1.0.0 |
| Release date | ISO-8601 |
| Model type | Fine-tuned VLM (projector + alignment layers) |
| Base model | Qwen2.5-VL 3B (or approved equivalent) |
| Licence | Apache-2.0 (or base model licence) |
| Fine-tuned components | Projector, alignment layers |
| Frozen components | Vision encoder, language backbone |

### 5.2 Intended use

| Field | Description |
|-------|-------------|
| Primary use | Visual question answering, image analysis, document OCR |
| Primary users | AI coding agents (OpenCode + Big Pickle) |
| Out-of-scope uses | Medical diagnosis, legal analysis, safety-critical decisions |
| Deployment | Local-only, behind `VisionModelAdapter` port |

### 5.3 Factors

| Factor | Description |
|--------|-------------|
| Relevant factors | Image resolution, lighting, occlusion, text density, UI complexity |
| Evaluation factors | Semantic accuracy, grounding precision, latency, peak RAM |

### 5.4 Metrics

| Metric | Definition | Result |
|--------|-----------|--------|
| Semantic accuracy | % correct answers (human-rated) | TBD |
| Grounding precision | % correct bounding boxes | TBD |
| Colour error | Mean RGB distance | TBD |
| Layout IoU | Mean IoU | TBD |
| Latency | Mean inference ms per image | TBD |
| Peak RAM | Peak RSS MB | TBD |

### 5.5 Dataset

| Field | Description |
|-------|-------------|
| Dataset ID | uvie-vqa-001 (or approved dataset) |
| Version | 1.0.0 |
| Licence | CC-BY-4.0 (or approved licence) |
| Size | Number of image-text pairs |
| Train/val/test split | 80/10/10 |
| Source | Documented in manifest |
| Provenance | Recorded acquisition date, transformations |

### 5.6 Compute

| Field | Description |
|-------|-------------|
| Hardware | 16 GB workstation, GPU |
| Training time | Hours |
| Peak VRAM | MB |
| Carbon footprint | Estimated kg CO2eq |

### 5.7 Limitations

| Limitation | Description |
|------------|-------------|
| Domain scope | Optimised for UI/screenshot/document understanding |
| Resolution | Max 448x448 input |
| Video | Sparse frame sampling only (not continuous perception) |
| Language | English primary |
| Hardware | Requires GPU for training; CPU inference possible but slow |

### 5.8 Ethical considerations

| Consideration | Policy |
|---------------|--------|
| PII | All personal/sensitive data removed |
| Bias | Evaluated for demographic fairness |
| Misuse | Not for surveillance or automated decision-making |
| Attribution | Dataset owners credited |

### 5.9 Version history

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | TBD | Initial fine-tuned prototype |

## 6. Adapter interface compliance

The fine-tuned model must conform to the `VisionModelAdapter` port:

| Port method | Implementation |
|-------------|----------------|
| `capabilities() -> ModelCapabilities` | Report supported tasks, input formats, output formats |
| `health_check() -> AdapterHealth` | Report model availability, memory usage |
| `analyze_image(asset, question, options) -> ModelObservation` | Run fine-tuned VLM inference |
| `analyze_video(...)` | Optional — sampled frame analysis |
| `embed_image(...)` | Optional — image embeddings |
| `close()` | Unload model, free GPU memory |

**Rule:** Application services never import vendor-specific SDKs directly. All model-specific code stays inside the adapter.

## 7. Training and evaluation artifacts

| Artifact | Location | Committed to Git? |
|----------|----------|-------------------|
| Model card | `research/model_cards/UVIE-VLM-v1.md` | Yes |
| Dataset manifest | `research/experiments/datasets/uvie-vqa-001.yaml` | Yes (manifest only) |
| Training config | `research/experiments/training-config.yaml` | Yes |
| Checkpoints | `research/experiments/checkpoints/` | No (gitignored) |
| Evaluation results | `research/experiments/eval-results.json` | Yes (summary only) |
| Benchmark report | `benchmarks/UVIE-VLM-v1-benchmark.md` | Yes |

## 8. Gate conditions

### Proceed to release only when:

- [ ] Fine-tuned model evaluated against Generation 1 baseline.
- [ ] All metrics meet or exceed improvement thresholds.
- [ ] No regression in deterministic tasks (colour, layout, pixel).
- [ ] Model card published with all required fields.
- [ ] Adapter interface compliance verified.
- [ ] Licence and ethics review complete.
- [ ] Explicit user approval for release.

### Stop conditions:

- [ ] Fine-tuned model underperforms Generation 1 baseline.
- [ ] Any regression in deterministic tasks.
- [ ] Licence incompatibility detected.
- [ ] PII or sensitive data found in fine-tuned model outputs.
- [ ] Compute or memory constraints exceeded.

## 9. Open decisions

- Which dataset to fine-tune on (must be approved per UVIE-RP-03).
- Fine-tuning scope (projector only vs alignment layers).
- Exact improvement thresholds (to be established from Gen 1 baseline benchmark).
- Model card publication venue.

## 10. Notes

- No training runs have been performed yet. This document defines the
  protocol; execution requires explicit user approval.
- No model weights are committed to Git (per .gitignore and ADR-001).
- The fine-tuned model, if produced, must be loadable through the
  `VisionModelAdapter` port without changes to application services.
- Generation 1 baseline must be benchmarked before fine-tuned evaluation
  can establish improvement thresholds.
