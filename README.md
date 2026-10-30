# UVIE --- Universal Vision Intelligence Engine

Local-first visual-intelligence service exposing image, video and visual
analysis capabilities to external AI agents through MCP, REST and a Python
SDK. Designed for OpenCode + Big Pickle integration (Generation 1).

## Status

Pre-release baseline (v0.1). Generation 1 uses pretrained VLM adapters
(initially Ollama); custom VLM research is a Generation 2 track.

## Quick start

```powershell
cd uvie
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
cp .env.example .env   # edit allowed_input_roots and model id
python -m pytest
```

Run the REST API:

```powershell
uvicorn uvie.api.server:app --host 127.0.0.1 --port 8765
```

## Architecture

Layered / hexagonal: `domain <- application <- adapters/infrastructure`.

- `src/uvie/domain` — domain objects, ports, error taxonomy
- `src/uvie/application` — use-case services, task router, result normaliser
- `src/uvie/media` — image/video validation and pipeline
- `src/uvie/intelligence` — CV, OCR, video, VLM ports
- `src/uvie/adapters` — MCP, REST, model adapters
- `src/uvie/api` — FastAPI routes
- `src/uvie/security` — path validation, rate limits
- `src/uvie/storage` — temp file lifecycle
- `src/uvie/observability` — structured logging

## Model strategy

No model weights ship with this repository. Configure a local VLM
(initially via Ollama) in `.env` / `config/model_profiles.yaml` after
benchmarking and licence review. Do not download models without explicit
approval.

## Governance

See `docs/GIT_GOVERNANCE_AND_RELEASE.md` for branch naming, commit
conventions, quality gates and release policy.
