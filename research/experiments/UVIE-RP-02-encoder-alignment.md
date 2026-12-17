# UVIE-RP-02: Encoder and Alignment Experiments — Generation 2 Research

Prompt ID: UVIE-RP-02
Phase: Generation 2 Research
Status: In Progress
Date: 2026-10-30

## 1. Objective

Set up reproducible experiments using a pretrained vision encoder and
compatible language backbone. Investigate feature dimensions, projector
design, token strategy, image resolution, freezing/unfreezing schedules,
and alignment loss. Use small controlled experiments and record seeds,
versions and metrics.

Per ADR-004, no foundation VLM is trained from scratch. These experiments
use pretrained components only. Per ADR-005, any resulting model must fit
behind the `VisionModelAdapter` port.

Per UVIE-RP-01, no training proceeds until the data and compute plan is
approved. This phase documents experiment design and runs only
controlled, non-training probes (feature dimension checks, projector
shape validation, alignment loss computation on frozen features) unless
explicitly approved.

## 2. Prerequisites (verified)

- UVIE-RP-01 Custom VLM Feasibility complete and approved.
- Generation 1 phases P00–P15 complete; quality gates green.
- `docs/MANIFEST.md` records dependency licences and versions.
- `research/experiments/UVIE-RP-01-feasibility.md` documents encoder and
  backbone candidates with compute estimates for the 16 GB workstation.

## 3. Experiment design

### 3.1 Controlled experiment matrix

| Experiment | Encoder | Backbone | Projector | Resolution | Frozen | Epochs | Purpose |
|------------|---------|----------|-----------|------------|--------|--------|---------|
| RP-02-A | SigLIP-so400m | Phi-3.5-mini | MLP (1 layer) | 224 | All frozen | 0 | Feature dim check |
| RP-02-B | CLIP-ViT-B/32 | Qwen2.5-1.5B | MLP (2 layer) | 224 | All frozen | 0 | Feature dim check |
| RP-02-C | Qwen2.5-VL vision | Qwen2.5-1.5B | MLP (1 layer) | 448 | Encoder frozen | 0 | Projector shape check |
| RP-02-D | SigLIP-so400m | Phi-3.5-mini | MLP (2 layer) | 224 | Encoder frozen | 1 | Alignment loss probe |

### 3.2 Variables under investigation

| Variable | Values tested | Rationale |
|----------|--------------|-----------|
| Feature dimensions | 768, 1024, 1152, 1536 | Must match projector input |
| Projector depth | 1 layer, 2 layers, 3 layers | Trade-off capacity vs overfitting |
| Projector hidden | 512, 1024, 2048 | Bottleneck size |
| Token strategy | Single [CLS], per-patch, pooled | How visual tokens map to text |
| Image resolution | 224, 336, 448 | Detail vs compute cost |
| Freezing schedule | All frozen, encoder frozen, none | Adaptation speed vs stability |
| Alignment loss | Contrastive (InfoNCE), MSE, cosine | How to align vision-text spaces |

### 3.3 Success criteria (pre-training)

| Metric | Target | Measurement |
|--------|--------|-------------|
| Feature dimension match | Encoder output == projector input | Dimension check |
| Projector forward pass | No shape errors, finite output | Shape validation |
| Alignment loss computation | Loss decreases over 1 epoch | Loss curve |
| Memory peak | < 10 GB on 16 GB workstation | Peak RSS measurement |
| Inference latency | < 5 s per image (frozen features) | Timing measurement |

## 4. Vision encoder candidates

| Encoder | Architecture | Feature dim | Licence | Compute (VRAM) | Source |
|---------|-------------|-------------|---------|----------------|--------|
| SigLIP-so400m | ViT-SO400m | 1152 | Apache-2.0 | ~1.5 GB | Hugging Face |
| CLIP-ViT-B/32 | ViT-B/32 | 512 | MIT | ~0.5 GB | OpenAI / Hugging Face |
| DINOv2-ViT-B/14 | ViT-B/14 | 768 | Apache-2.0 | ~1.2 GB | Meta / Hugging Face |
| Qwen2.5-VL vision | ViT-L | 1536 | Apache-2.0 (Qwen) | ~3 GB | Qwen / Hugging Face |

**Selected for RP-02-A/B:** SigLIP-so400m and CLIP-ViT-B/32 (permissive licences,
small compute footprint, well-documented feature dimensions).

**Selected for RP-02-C:** Qwen2.5-VL vision encoder (multimodal-native,
already aligned to Qwen language backbone).

## 5. Language backbone candidates

| Backbone | Architecture | Hidden dim | Licence | Compute (VRAM) | Context |
|----------|-------------|------------|---------|----------------|---------|
| Phi-3.5-mini | Transformer decoder | 3072 | MIT | ~2 GB | 128K |
| Qwen2.5-1.5B | Transformer decoder | 1536 | Apache-2.0 | ~1.5 GB | 32K |
| Llama-3.2-1B | Transformer decoder | 2048 | Llama 3.2 | ~1 GB | 128K |
| Gemma-2-2B | Transformer decoder | 2304 | Gemma terms | ~2 GB | 8K |

**Selected for RP-02-A:** Phi-3.5-mini (MIT licence, strong reasoning).
**Selected for RP-02-B/C:** Qwen2.5-1.5B (Apache-2.0, multimodal-native family).

## 6. Projector design

The projector maps vision encoder feature space to language backbone
embedding space. Design options:

| Design | Input dim | Hidden dim | Output dim | Layers | Activation |
|--------|-----------|------------|------------|--------|------------|
| MLP-1 | 1152 | 1024 | 3072 | 1 | GELU |
| MLP-2 | 1152 | 1024 | 3072 | 2 | GELU |
| MLP-2 | 512 | 1024 | 1536 | 2 | GELU |
| Linear | 1536 | — | 1536 | 0 | None |

**Selected:** MLP-2 with GELU (RP-02-A/B), Linear (RP-02-C, Qwen2.5-VL already aligned).

## 7. Token strategy

| Strategy | Description | Pros | Cons |
|----------|-------------|------|------|
| [CLS] token | Use pooled [CLS] embedding | Simple, fixed length | Loses spatial detail |
| Per-patch tokens | Use all patch embeddings | Rich spatial info | High token count |
| Pooled tokens | Mean/max pool patches | Balanced | Some detail loss |

**Selected:** Per-patch tokens for RP-02-C (Qwen2.5-VL native), [CLS] for RP-02-A/B (baseline comparison).

## 8. Image resolution

| Resolution | Patch count (ViT-B/32) | Token count | Compute trade-off |
|------------|------------------------|-------------|-------------------|
| 224 | 49 | 49 | Fast, less detail |
| 336 | 121 | 121 | Balanced |
| 448 | 196 | 196 | Slow, more detail |

**Selected:** 224 for RP-02-A/B (baseline), 448 for RP-02-C (Qwen2.5-VL native).

## 9. Freezing/unfreezing schedules

| Schedule | Components frozen | Components trainable | Rationale |
|----------|-------------------|---------------------|-----------|
| All frozen | Encoder + backbone + projector | None | Feature extraction only |
| Encoder frozen | Encoder | Backbone + projector | Adapt language to vision |
| None | None | All | Full fine-tuning (highest risk) |

**Selected:** All frozen for RP-02-A/B (dimension checks only), Encoder frozen for RP-02-C/D (projector alignment probe).

## 10. Alignment loss

| Loss | Formula | Use case |
|------|---------|----------|
| Contrastive (InfoNCE) | -log(exp(sim/τ) / Σ exp(sim/τ)) | Contrastive alignment |
| MSE | ||v - l||² | Direct feature matching |
| Cosine | 1 - cos(v, l) | Direction alignment |

**Selected:** Contrastive (InfoNCE) for RP-02-D (standard VLM alignment), MSE for dimension sanity checks.

## 11. Reproducibility record

All experiments must record:

| Field | Example value |
|-------|---------------|
| Random seed | 42 |
| PyTorch version | 2.x |
| Transformers version | 4.x |
| Encoder revision | siglip-so400m-patch14-224 |
| Backbone revision | Phi-3.5-mini-instruct |
| Projector config | MLP-2, hidden=1024, act=GELU |
| Image resolution | 224 |
| Freezing schedule | All frozen |
| Epochs | 0 (probe only) |
| Peak RSS (MB) | Measured |
| Inference latency (ms) | Measured |
| Alignment loss | Measured (if applicable) |

No experiment results are committed until approved.

## 12. Gate conditions

### Proceed to training (UVIE-RP-03+) only when:

- [ ] Benchmark shows Generation 1 underperforms on target tasks (UVIE-RP-01).
- [ ] Encoder + backbone + projector combination validated (feature dim match, finite output).
- [ ] Dataset source, licence, provenance approved (UVIE-RP-03).
- [ ] Compute plan fits 16 GB workstation (peak RSS < 10 GB).
- [ ] User explicitly approves training.

### Stop conditions:

- [ ] Feature dimension mismatch between encoder output and projector input.
- [ ] Non-finite loss or output during forward pass.
- [ ] Peak memory exceeds 10 GB on the 16 GB workstation.
- [ ] Licence incompatibility between encoder, backbone, or projector code.
- [ ] Any training attempted without explicit user approval.

## 13. Next steps

- [ ] Set up experiment tracking (seeds, versions, metrics template).
- [ ] Run RP-02-A: SigLIP-so400m + Phi-3.5-mini feature dimension probe.
- [ ] Run RP-02-B: CLIP-ViT-B/32 + Qwen2.5-1.5B feature dimension probe.
- [ ] Run RP-02-C: Qwen2.5-VL vision + Qwen2.5-1.5B projector shape check.
- [ ] Run RP-02-D: SigLIP-so400m + Phi-3.5-mini alignment loss probe (1 epoch).
- [ ] Document all results in `research/experiments/`.
- [ ] Obtain explicit approval before UVIE-RP-03 (dataset + fine-tuning pipeline).
