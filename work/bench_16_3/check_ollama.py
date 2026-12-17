"""Check the local Ollama state before running real-world validation."""

from __future__ import annotations

import json

import httpx

try:
    tags = httpx.get("http://127.0.0.1:11434/api/tags", timeout=5.0).json()
    names = [m.get("name") for m in tags.get("models", [])]
    print(json.dumps({"reachable": True, "models": names}, indent=2))
except Exception as exc:  # noqa: BLE001
    print(json.dumps({"reachable": False, "error": str(exc)}, indent=2))
