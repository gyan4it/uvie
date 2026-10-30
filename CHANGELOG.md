# Changelog

All notable changes to UVIE will be documented in this file.

The format is based on Keep a Changelog, and this project adheres to
Semantic Versioning.

## [Unreleased]

### Added

- Domain layer under `src/uvie/domain/`: enums, models (MediaAsset,
  AnalysisRequest, Finding, Evidence, AnalysisResult, BoundingBox,
  ModelObservation, ModelMetadata), stable error taxonomy, adapter ports
  (VisionModelAdapter, ImageProcessor, VideoProcessor, ColorAnalyzer,
  LayoutAnalyzer, OCRAdapter, TaskRouter, ResultNormalizer), Pydantic
  boundary schemas (AnalyzeRequest, AnalyzeResponse, ErrorResponse) and
  configuration schema (UvieConfig).
- Application config loader: YAML file with `UVIE__`-prefixed environment
  overrides (P02).
- Contract tests: schema round-trip validation and error-taxonomy tests.
- Unit tests: domain model construction and config loading.
- Resolved Python version open decision: `requires-python = ">=3.11"`
  (dev environment validated on 3.14.7).

- Initial repository bootstrap (P00): directory layout, pyproject.toml,
  .gitignore, config, docs, AGENTS.md, README.md, CHANGELOG.md,
  CONTRIBUTING.md, SECURITY.md, LICENSE.
- ADR-0001: project bootstrap and governance.
- Package skeleton under `src/uvie/` (ports only, no behaviour).
- Test skeleton under `tests/`.

### Changed

- Moved root `0*_*.md` documents into `uvie/docs/`.

## [0.1.0] - P01 Requirements and Architecture Traceability

### Added

- `docs/requirements_traceability.csv`: requirement → component → API/tool → test → phase mapping for all SRS requirements.
- ADR-0002: Python version (3.11/3.12 target; dev machine runs 3.14.7).
- ADR-0003: MCP SDK (official Python MCP SDK, stdio transport).
- ADR-0004: Inference backend (Ollama initial candidate, not required dependency).
- ADR-0005: OCR engine (replaceable OCRAdapter port; no engine selected).
- ADR-0006: Storage policy (private temp dir, configurable retention, cleanup after success/failure).
- ADR-0007: Video policy (ffprobe/ffmpeg via argument arrays, bounded frame extraction).

### Open decisions

- Validate Python 3.14.7 or require managed 3.11/3.12 installation.
- Which compact VLM to pin (e.g. Qwen2.5-VL 3B) after memory/latency/licence benchmarking.
- Which OCR engine to adopt after licence review and local benchmarking.
- Which model ID to configure (currently `CONFIGURE_AFTER_BENCHMARK`).

