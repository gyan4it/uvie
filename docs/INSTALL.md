# UVIE Installation Guide

Version: 2.2.1
Platform: Windows 11 (development target)

## 1. Prerequisites

| Requirement | Detail |
|-------------|--------|
| OS | Windows 11 |
| Python | 3.11 or 3.12 (3.14+ NOT supported by baseline) |
| RAM | 16 GB recommended (development target) |
| Disk | ~2 GB for venv + dependencies |

### Optional components

| Component | Purpose | Install |
|-----------|---------|---------|
| Ollama | Local VLM inference backend | https://ollama.com |
| Tesseract-OCR | OCR document extraction | https://github.com/tesseract-ocr/tesseract |
| FFmpeg/ffprobe | Video probing (optional) | https://ffmpeg.org |

## 2. Install Python

Download Python 3.11 or 3.12 from https://python.org. During installation,
check "Add Python to PATH".

Verify:
```powershell
python --version
```
Must report Python 3.11.x or 3.12.x.

## 3. Clone and set up the repository

```powershell
# Create workspace directory
New-Item -ItemType Directory -Path "C:/UVIE/workspace" -Force

# Navigate to the UVIE package
cd D:\UVIE_Development_Package\uvie

# Create virtual environment
python -m venv .venv

# Activate virtual environment
.venv\Scripts\Activate.ps1

# Install UVIE with development dependencies
python -m pip install -e ".[dev]"
```

## 4. Configure environment

Copy the example environment file and edit for your workstation:

```powershell
cp .env.example .env
```

Edit `.env` with a text editor:

- `UVIE_ALLOWED_INPUT_ROOTS` — set to your local workspace (e.g.
  `C:/UVIE/workspace`). Media paths outside these roots are rejected.
- `UVIE_OLLAMA_MODEL_ID` — set after benchmarking and licence review
  (default is `CONFIGURE_AFTER_BENCHMARK`, which means no model is
  configured).
- `UVIE_HOST` — default `127.0.0.1` (loopback only).
- `UVIE_PORT` — default `8765`.

No secrets should be stored in `.env`. `.env` is gitignored and never
committed.

## 5. Run the test suite

```powershell
python -m pytest
```

All tests should pass (129+ tests, excluding real-model tests which
require a configured VLM).

## 6. Run the REST API

```powershell
uvicorn uvie.api.server:app --host 127.0.0.1 --port 8765
```

Or use the CLI entry point:
```powershell
uvie serve
```

The API is available at `http://127.0.0.1:8765/v1/health`.

## 7. Run the MCP server (for OpenCode integration)

```powershell
uvie
```

Or:
```powershell
python -m uvie.cli
```

The MCP server runs over stdio. Configure it in OpenCode's
`opencode.jsonc` (see P13 integration instructions in `AGENTS.md`).

## 8. Verify installation

```powershell
# Quality gates
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m pytest

# Health check
curl http://127.0.0.1:8765/v1/health
```

## 9. Uninstall

```powershell
.venv\Scripts\Activate.ps1
python -m pip uninstall uvie
Remove-Item -Recurse -Force .venv
```

## 10. Supported file formats and limits

| Category | Limit | Default |
|----------|-------|---------|
| Max image bytes | File size | 20 MB |
| Max video bytes | File size | 200 MB |
| Max pixels | Image resolution | 40,000,000 |
| Max video duration | Seconds | 300 |
| Max video frames | Count | 48 |
| Max concurrent VLM requests | Count | 1 |
| Temp retention | Minutes | 30 |

Image formats: PNG, JPEG, BMP, WebP, TIFF (validated by content
signature, not extension alone).

Video formats: Whatever OpenCV VideoCapture can decode on the host
system.

## 11. Model configuration

No model weights ship with this repository. To enable semantic image
analysis:

1. Install Ollama (https://ollama.com).
2. Pull a compact VLM (e.g. `ollama pull qwen2.5-vl:3b` after licence
   review).
3. Edit `.env`:
   ```
   UVIE_OLLAMA_MODEL_ID=qwen2.5-vl:3b
   ```
4. Restart UVIE.

Benchmark memory and latency on your 16 GB workstation before pinning a
production model.
