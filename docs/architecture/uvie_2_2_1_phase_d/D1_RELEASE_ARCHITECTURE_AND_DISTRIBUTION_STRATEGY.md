# UVIE 2.2.1 — Phase D1: Release Architecture and Distribution Strategy

## 1. Purpose

This document defines the release architecture and distribution strategy for UVIE 2.2.1 after
Phase A–C. It is a documentation-only phase: no runtime behavior, public API, or test contract is
changed.

## 2. Release identity

| Field | Value |
|-------|-------|
| Product | Universal Vision Intelligence Engine (UVIE) |
| Version | 2.2.1 |
| Status | Release candidate (Phase C complete, PASS WITH LIMITATIONS) |
| Licence | MIT |
| Primary platform | Windows 11 |
| Supported Python | 3.11, 3.12 |
| Default transport | MCP over stdio |
| Optional transport | REST over loopback |
| VLM backend | Local Ollama (optional) |
| OCR backend | Tesseract-OCR (optional) |

## 3. Release architecture

UVIE 2.2.1 is a local-first application. The release artifact contains code and configuration only;
it does not contain model weights, datasets, private media, secrets or temporary outputs.

```
uvie (package)
├── adapters/mcp          MCP stdio transport and tool registry
├── adapters/models       Ollama adapter
├── api                   FastAPI REST application
├── application           Canonical services, orchestrator, reliability, provenance
├── domain                Contracts, enums, validation, ports
├── intelligence          OCR, CV, video processors
├── media                 Media validation, PDF ingestion, tiling
├── security              Path validation and media security
└── storage               Temporary file lifecycle
```

Runtime architecture:

```
MCP/REST client
  -> transport adapter
  -> shared dependency construction
  -> VisualReasoningOrchestrator
  -> application services
  -> adapters / media processors
  -> local files and optional local model runtime
```

Key release properties:

- One canonical orchestrator shared by MCP and REST.
- One shared service graph constructed by `build_default_dependencies()`.
- No duplicate PDF or conflict-detection implementation in transport code.
- No paid API or cloud dependency.
- No model weights in the repository or package.
- No database or persistence layer.

## 4. Distribution channels

### 4.1 Source repository

- Branch: `feature/p15-security-release` or promoted release branch.
- Tag: `v2.2.1` after final authorization.
- Contents: source, tests, docs, configuration templates.
- Excludes: `.env`, `.venv`, model files, datasets, private media, temporary outputs.

### 4.2 Python package

- Build backend: Hatchling.
- Package root: `src/uvie`.
- Console entry point: `uvie = "uvie.cli:main"`.
- Install:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  python -m pip install -e ".[dev]"
  ```
- Development dependencies are optional (`.[dev]`, `.[docs]`).

### 4.3 MCP distribution

- Transport: stdio.
- Server entry point: `uvie` or `python -m uvie.cli`.
- OpenCode integration is configured in the user's MCP client configuration.
- MCP tool names and input schemas are public contracts and must remain stable.

### 4.4 REST distribution

- Host: loopback (`127.0.0.1`) by default.
- Port: configurable, default `8765`.
- REST is a subset of MCP capabilities and does not expose PDF analysis.

### 4.5 Optional runtime components

- Ollama for VLM inference.
- Tesseract-OCR for OCR.
- FFmpeg/ffprobe for optional video tooling (OpenCV is used for core video processing).

## 5. Versioning and compatibility

- Semantic versioning applies.
- UVIE 2.2.1 is a minor release over the 2.2 baseline.
- MCP tool names, input schemas and response shapes are public interfaces.
- REST response shapes are public interfaces.
- New fields are additive where possible.
- Breaking changes require a versioned migration decision.

## 6. Packaging and artifact boundaries

Included in release artifacts:

- Source code under `src/uvie`
- Tests under `tests`
- Documentation under `docs`
- Configuration templates (`config.yaml`, `.env.example`)
- `pyproject.toml`, `README.md`, `CHANGELOG.md` when present

Excluded from release artifacts:

- `.env`
- `.venv`, `venv`
- model weights and model caches
- datasets and private media
- temporary outputs and logs
- benchmark dumps and private evaluation data
- `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`

## 7. Security and governance

- No secrets in Git.
- No arbitrary shell execution from tool arguments.
- No arbitrary URL fetches by default.
- Path access restricted to configured roots.
- REST defaults to loopback.
- Raw media and paths are not logged.
- Media and decoder limits are enforced.
- Temporary files are private and cleaned.
- Dependencies are reviewed and pinned with upper bounds.

## 8. Quality and validation requirements

Before release:

```powershell
python -m pytest
ruff check .
ruff format --check .
mypy src
```

Required evidence:

- Test count and pass/fail result.
- Lint, format and type-check result.
- Memory and latency measurements.
- Known limitations.
- Security review.
- Clean Windows install test.

## 9. Model and data governance

- No model weights ship with the repository.
- Model selection, revision, digest, licence and usage restrictions must be recorded before distribution.
- Datasets are not shipped; test fixtures are synthetic and generated at test time.
- Evaluation data containing private or sensitive content must not be distributed.

## 10. Release checklist

- [ ] Version and changelog set.
- [ ] Unit, integration and contract tests pass.
- [ ] MCP and REST parity verified for shared endpoints.
- [ ] OpenCode + Big Pickle integration smoke test passes.
- [ ] Supported file formats and limits documented.
- [ ] Model/runtime/licence manifest complete.
- [ ] No model files or private data in release package.
- [ ] Security review complete.
- [ ] Memory/latency benchmark published.
- [ ] Known limitations documented.
- [ ] Clean Windows install tested.
- [ ] Rollback and troubleshooting instructions available.

## 11. Rollback strategy

- Release from a tagged baseline commit.
- Keep the previous tag available.
- If a release defect is found, revert to the previous tag and publish a patch release.
- Do not rewrite published history.

## 12. Known release limitations

- JobQueue reliability is deferred.
- Temp-file crash recovery is deferred.
- REST PDF parity is not provided.
- Live model quality has not been benchmarked in this phase.
- In-flight HTTP cancellation is not supported.
- Conflict detection is conservative and rule-based.

## 13. Status

Phase D1 defines the release architecture and distribution strategy. It does not authorize deployment,
publishing or commit creation.
