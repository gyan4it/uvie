# UVIE Model / Runtime / Licence Manifest

Version: 0.1.0
Status: Pre-release baseline
Date: 2026-10-30

## 1. Models

No model weights ship with this repository. The configured VLM adapter is a
placeholder pending benchmark and licence review.

| Field | Value |
|-------|-------|
| Default adapter | `ollama` |
| Model ID | `CONFIGURE_AFTER_BENCHMARK` |
| Base URL | `http://127.0.0.1:11434` |
| Timeout seconds | 180 |
| Status | Not configured — no model pinned |

### Pending decisions

- Which compact VLM to pin (e.g. Qwen2.5-VL 3B) after memory/latency/licence benchmarking.
- Model revision/tag/digest — to be recorded after selection.
- Model licence and usage restrictions — to be reviewed before distribution.

## 2. Runtimes

| Component | Runtime | Version constraint | Notes |
|-----------|---------|-------------------|-------|
| Python | CPython | >=3.11, <3.14 | Pinned to 3.11/3.12 for baseline; dev machine runs 3.14.7 |
| FastAPI | Python | >=0.110.0,<0.144 | REST API framework |
| MCP SDK | Python | >=1.0.0,<2 | Official Python MCP SDK, stdio transport |
| OpenCV | Python | >=4.8.0,<5 | CV, layout, video processing |
| Pillow | Python | >=10.0.0,<13 | Image decode, colour analysis |
| NumPy | Python | >=1.26.0,<3 | Array operations |
| Pydantic | Python | >=2.5.0,<3 | Schema validation |
| PyYAML | Python | >=6.0.1,<7 | Configuration |
| Uvicorn | Python | >=0.27.0,<1 | ASGI server |
| httpx | Python | >=0.27.0,<1 | SDK HTTP client |
| python-multipart | Python | >=0.0.6,<0.1 | FastAPI form parsing |

### Optional / external

| Component | Status | Notes |
|-----------|--------|-------|
| Ollama | Optional | Local VLM inference backend; not a hard dependency |
| Tesseract-OCR | Optional | OCR engine; installed separately at `C:\Program Files\Tesseract-OCR\tesseract.exe` (v5.4.0) |
| FFmpeg/ffprobe | Optional | Video probing; not currently used (OpenCV VideoCapture used instead) |

## 3. Dependencies (pinned in pyproject.toml)

All production dependencies are declared in `pyproject.toml` with upper bounds
for reproducibility. Development dependencies (pytest, ruff, mypy) are in the
`dev` extra.

### Licence inventory (dependencies)

| Package | Licence | Source |
|---------|---------|--------|
| fastapi | MIT | PyPI |
| pydantic | MIT | PyPI |
| python-multipart | MIT | PyPI |
| pyyaml | MIT | PyPI |
| httpx | MIT | PyPI |
| mcp | MIT | PyPI |
| opencv-python | Apache-2.0 | PyPI |
| pillow | HPND | PyPI |
| numpy | BSD-3-Clause | PyPI |
| uvicorn | BSD-3-Clause | PyPI |

All dependency licences are permissive and compatible with the MIT project
licence. No copyleft dependencies are included.

## 4. Data / datasets

No datasets ship with this repository. Test fixtures are small, synthetic,
CC0-licensed images generated at test time (see `tests/fixtures/MANIFEST.md`).

## 5. Project licence

| Field | Value |
|-------|-------|
| Licence | MIT |
| Copyright | 2026 UVIE Development Package |

## 6. Distribution restrictions

- No model weights or datasets are included in distributable builds.
- No model files or private data are committed to Git.
- `.env` (containing local paths and model IDs) is gitignored; never committed.
- Model/dataset licences must be reviewed before distribution or commercial use.

## 7. Review cadence

This manifest must be updated whenever:
- A model is pinned or changed.
- A dependency is added, removed, or version-bumped.
- A new runtime (Ollama, Transformers, etc.) is enabled.
- A dataset is acquired for evaluation or research.
