# UVIE Troubleshooting Guide

Version: 0.1.0

## 1. Installation issues

### `python --version` reports 3.14+

UVIE's pinned baseline requires Python 3.11 or 3.12. Python 3.14+ is NOT
supported (classifiers, ruff target-version = "py311", mypy
python_version = "3.11").

**Fix:** Install Python 3.11 or 3.12 from https://python.org and use that
interpreter for the venv.

### `pip install -e ".[dev]"` fails

**Fix:** Ensure you are inside the activated `.venv`:
```powershell
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```
Never install into the system Python.

### `ruff`, `mypy`, or `pytest` not importable

**Fix:** Run `python -m pip install -e ".[dev]"` inside the activated venv,
then verify:
```powershell
python -c "import ruff, mypy, pytest; print('ok')"
```

## 2. Configuration issues

### `.env` does not exist

**Fix:** Copy from the example:
```powershell
cp .env.example .env
```
Then edit `UVIE_ALLOWED_INPUT_ROOTS` and `UVIE_OLLAMA_MODEL_ID`.

### `PATH_NOT_ALLOWED` error

The supplied media path is outside the configured allowed input roots.

**Fix:** Add the parent directory of your media files to
`UVIE_ALLOWED_INPUT_ROOTS` in `.env`, then restart UVIE. Use absolute
local paths only. Remote URLs are disabled by default.

### `MODEL_NOT_CONFIGURED` error

No VLM is configured (`UVIE_OLLAMA_MODEL_ID=CONFIGURE_AFTER_BENCHMARK`).

**Fix:** This is expected for deterministic tools
(`uvie_extract_colors`, `uvie_analyze_layout`, `uvie_compare_images`)
which work without a model. For semantic tools
(`uvie_analyze_image`, `uvie_visual_question`, `uvie_analyze_video`),
install Ollama, pull a VLM, and set `UVIE_OLLAMA_MODEL_ID` in `.env`.

## 3. MCP server issues

### OpenCode cannot discover UVIE tools

**Fix:** Verify UVIE is configured in
`C:/Users/Gyan4/.config/opencode/opencode.jsonc` under the `mcp` section
with server name `uvie`. The command should point to the venv Python:
```jsonc
"uvie": {
  "type": "local",
  "command": [
    "D:\\UVIE_Development_Package\\uvie\\.venv\\Scripts\\python.exe",
    "-m", "uvie.cli"
  ],
  "enabled": true
}
```
Restart OpenCode after changing the config.

### MCP server crashes on startup

**Fix:** Run the MCP server directly to see the error:
```powershell
.venv\Scripts\Activate.ps1
python -m uvie.cli
```
Check that all dependencies are installed and `.env` is configured.

## 4. REST API issues

### `uvicorn` not found

**Fix:** Install with dev extras:
```powershell
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

### API returns 403 for valid paths

The path is outside `UVIE_ALLOWED_INPUT_ROOTS`.

**Fix:** Update `.env` with the correct allowed roots and restart the API.

### API returns 503 for model requests

The Ollama adapter is unavailable (Ollama not running or model not
pulled).

**Fix:** Start Ollama (`ollama serve`), pull the model
(`ollama pull <model>`), and verify `UVIE_OLLAMA_BASE_URL` in `.env`.

## 5. Video issues

### Video file cannot be opened

OpenCV VideoCapture may not support the video codec on this system.

**Fix:** Install ffmpeg/ffprobe and ensure the codec is supported. Try
converting the video to MP4/H.264.

### Video analysis returns no frames

The video may be too short, have an unsupported codec, or exceed the
duration limit (300 seconds).

**Fix:** Check video duration and codec. Reduce duration or use a shorter
clip.

## 6. OCR issues

### Tesseract not found

Tesseract-OCR is not installed or not on PATH.

**Fix:** Install Tesseract-OCR (v5.4.0 verified at
`C:\Program Files\Tesseract-OCR\tesseract.exe`) and ensure it is on the
system PATH. The Tesseract adapter degrades gracefully when Tesseract is
not available.

## 7. Performance issues

### High memory usage

Avoid loading multiple large models simultaneously. Default to one VLM
inference at a time. Use bounded image sizes and video frame sampling.

**Fix:** Set `UVIE_MAX_CONCURRENT_VLM_REQUESTS=1` and
`UVIE_MAX_VIDEO_FRAMES=48` in `.env`.

### Slow inference

Cold-start latency is high for VLMs. Warm inference is faster.

**Fix:** Benchmark on your 16 GB workstation and record baseline
measurements. Use a compact model (e.g. Qwen2.5-VL 3B).

## 8. Test failures

### Tests fail after fresh install

**Fix:** Run quality gates in order:
```powershell
python -m ruff check .
python -m ruff format --check .
python -m mypy src
python -m pytest
```
If tests fail, check that `.env` exists and all dependencies are installed.

### Real-model tests are skipped

Real-model tests require `-m real_model` and a configured VLM. They are
excluded from the default suite.

**Fix:** Run with model tests only if a VLM is configured:
```powershell
python -m pytest -m real_model
```

## 9. Error codes

| Code | Meaning | Retryable |
|------|---------|-----------|
| `MEDIA_UNSUPPORTED` | Format not supported | No |
| `MEDIA_INVALID` | File is malformed | No |
| `MEDIA_TOO_LARGE` | Exceeds size limit | No |
| `PATH_NOT_ALLOWED` | Outside allowed roots | No |
| `ADAPTER_UNAVAILABLE` | Adapter not available | Yes |
| `MODEL_NOT_CONFIGURED` | No model configured | No |
| `MODEL_TIMEOUT` | Model request timed out | Yes |
| `TASK_UNSUPPORTED` | Task not supported | No |
| `INTERNAL_ERROR` | Internal failure | No |

## 10. Getting help

Check `docs/LIMITATIONS.md` for known limitations. For security issues,
report privately to the project maintainer — do not open public issues
for security vulnerabilities.
