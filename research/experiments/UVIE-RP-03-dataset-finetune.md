# UVIE-RP-03: Dataset and Fine-tuning Pipeline — Generation 2 Research

Prompt ID: UVIE-RP-03
Phase: Generation 2 Research
Status: In Progress
Date: 2026-10-30

## 1. Objective

Implement data manifests, source/licence/provenance fields, deduplication,
quality filters, train/validation/test splits, image-text pair validation
and contamination checks. Build training configuration and checkpoint
management. Never scrape or redistribute unlicensed data.

Per UVIE-RP-01 and UVIE-RP-02, no training proceeds until the data and
compute plan is explicitly approved. This phase documents pipeline design
and prepares dataset infrastructure; it does not acquire or process any
dataset unless approved.

Per ADR-004, no foundation VLM is trained from scratch. Fine-tuning only
adapts approved components (e.g. projector, alignment layers) on approved
data.

Per ADR-005, any fine-tuned model must fit behind the `VisionModelAdapter`
port.

## 2. Prerequisites (verified)

- UVIE-RP-01 Custom VLM Feasibility complete and approved.
- UVIE-RP-02 Encoder and Alignment Experiments complete and approved.
- Generation 1 phases P00–P15 complete; quality gates green.
- `research/experiments/UVIE-RP-01-feasibility.md` documents benchmark
  and data plan requirements.
- `research/experiments/UVIE-RP-02-encoder-alignment.md` documents
  encoder/backbone selection and reproducibility record template.

## 3. Dataset pipeline design

### 3.1 Data manifest schema

Every dataset entry must record:

| Field | Type | Example | Required |
|-------|------|---------|----------|
| source_url | string | `https://example.com/dataset` | Yes |
| owner | string | `ExampleOrg` | Yes |
| licence | string | `CC-BY-4.0` | Yes |
| acquisition_date | ISO-8601 | `2026-10-30` | Yes |
| transformations | list[str] | `["resize_224", "jpeg_quality_90"]` | Yes |
| personal_sensitive_data | bool | `false` | Yes |
| dedup_method | string | `phash_similarity_0.95` | Yes |
| split_method | string | `stratified_80_10_10` | Yes |
| retention_days | int | `365` | Yes |
| deletion_rule | string | `delete_after_project` | Yes |

### 3.2 Manifest format (YAML)

```yaml
dataset_id: uvie-vqa-001
name: UVIE Visual QA Dataset v1
version: 1.0.0
source_url: https://example.com/uvie-vqa-v1
owner: UVIE Development
licence: CC-BY-4.0
acquisition_date: "2026-10-30"
transformations:
  - resize_to_224
  - center_crop
  - jpeg_quality_95
personal_sensitive_data: false
dedup_method: perceptual_hash_similarity_0.95
split_method: stratified_random_80_10_10
retention_days: 365
deletion_rule: delete_after_project_completion
samples:
  - image_id: img_0001
    image_path: datasets/uvie-vqa-001/images/img_0001.png
    text: "A dashboard with a left navigation panel and a main content area."
    task: image.analyze
    source: synthetic
    licence: CC0
    quality_score: 1.0
    split: train
```

### 3.3 Deduplication

| Method | Description | Threshold |
|--------|-------------|-----------|
| Perceptual hash | pHash similarity on resized images | 0.95 |
| Exact duplicate | SHA-256 content match | Exact |
| Near-duplicate text | Levenshtein distance on captions | 0.90 |
| Cross-split | No image appears in multiple splits | Enforced |

### 3.4 Quality filters

| Filter | Description | Threshold |
|--------|-------------|-----------|
| Image decodable | Pillow/OpenCV can open | Required |
| Min resolution | 224x224 minimum | Required |
| Max resolution | 448x448 maximum | Required |
| Caption non-empty | Text caption present | Required |
| Caption length | 5-500 characters | Required |
| No PII | Personal data removed | Required |
| Licence compatible | Permissive licence only | Required |

### 3.5 Train/validation/test splits

| Split | Proportion | Purpose |
|-------|------------|---------|
| Train | 80% | Model fine-tuning |
| Validation | 10% | Hyperparameter tuning, early stopping |
| Test | 10% | Final evaluation (held out) |

**Constraint:** Stratified by task type (image.analyze, visual_question,
document.analyze, etc.) to ensure balanced representation.

### 3.6 Contamination checks

| Check | Description | Action |
|-------|-------------|--------|
| Test-train overlap | No image in both train and test | Remove from train |
| Caption leakage | Near-identical captions across splits | Deduplicate |
| Evaluation set contamination | Test images in Gen 1 eval set | Flag and exclude |
| Duplicate images | SHA-256 match within dataset | Keep one copy |

### 3.7 Image-text pair validation

| Validation | Description |
|------------|-------------|
| Image exists | File path resolves to readable image |
| Text matches image | Caption describes image content (spot-checked) |
| Task alignment | Task label matches image content type |
| No PII | No faces, license plates, documents with personal data |

## 4. Training configuration

### 4.1 Training config schema (YAML)

```yaml
training:
  model_adapter: ollama
  base_model: qwen2.5-vl:3b
  components_to_train: [projector, alignment_layers]
  components_frozen: [vision_encoder, language_backbone]
  learning_rate: 1.0e-4
  batch_size: 4
  epochs: 3
  warmup_steps: 100
  weight_decay: 0.01
  gradient_accumulation_steps: 1
  mixed_precision: true
  device: cuda
  seed: 42

data:
  dataset_id: uvie-vqa-001
  split: train
  batch_shuffle: true
  num_workers: 2

checkpoint:
  save_strategy: epoch
  save_total_limit: 3
  monitor: val_loss
  mode: min
  early_stopping_patience: 2

logging:
  log_dir: research/experiments/logs/
  log_every_n_steps: 10
  tensorboard: false
```

### 4.2 Checkpoint management

| Aspect | Policy |
|--------|--------|
| Save frequency | Every epoch |
| Max checkpoints | 3 (latest + best val_loss + best val_accuracy) |
| Checkpoint contents | Model weights, optimizer state, epoch, metrics |
| Storage location | `research/experiments/checkpoints/` (not committed to Git) |
| Resume training | From latest checkpoint by default |

## 5. Licence and ethics compliance

| Requirement | Policy |
|-------------|--------|
| No unlicensed data | All data must have explicit, permissive licence |
| No scraping | No automated scraping without explicit approval |
| No redistribution | No redistribution of non-redistributable data |
| PII removal | All personal/sensitive data removed before use |
| Attribution | Dataset owners credited in model card |
| Licence inventory | All datasets recorded in `docs/MANIFEST.md` |

## 6. Compute constraints (16 GB workstation)

| Component | Estimated VRAM |
|-----------|----------------|
| Base model (Qwen2.5-VL 3B) | ~3 GB |
| Projector + alignment layers | ~0.5 GB |
| Activations (batch=4, 224px) | ~1 GB |
| Optimizer states (AdamW) | ~1 GB |
| Total peak | ~5.5 GB |

**Constraint:** Fits within 16 GB workstation with headroom. Default to
one training process at a time. Mixed precision (fp16/bf16) recommended.

## 7. Gate conditions

### Proceed to UVIE-RP-04 (fine-tuned prototype) only when:

- [ ] Dataset manifest schema approved with all required fields.
- [ ] Deduplication, quality filters, and split logic implemented and tested.
- [ ] Contamination checks pass (no train-test overlap).
- [ ] Dataset licence approved and recorded in `docs/MANIFEST.md`.
- [ ] Training config validated against 16 GB workstation constraints.
- [ ] Explicit user approval for fine-tuning.

### Stop conditions:

- [ ] Any unlicensed or scraped data detected.
- [ ] PII or sensitive data found in dataset.
- [ ] Train-test overlap detected.
- [ ] Compute plan exceeds workstation capacity.
- [ ] Any fine-tuning attempted without explicit user approval.

## 8. Next steps

- [ ] Create dataset manifest template at `research/experiments/manifest-template.yaml`.
- [ ] Implement deduplication script (perceptual hash).
- [ ] Implement train/validation/test split script.
- [ ] Implement contamination check script.
- [ ] Create training config template at `research/experiments/training-config-template.yaml`.
- [ ] Create checkpoint management plan.
- [ ] Obtain explicit approval before any dataset acquisition or fine-tuning.

## 9. Open decisions

- Which dataset to use (must be licensed and approved).
- Fine-tuning scope (projector only vs alignment layers vs full adapter).
- Checkpoint storage location outside Git.
- Evaluation protocol for fine-tuned model vs Generation 1 baseline.
