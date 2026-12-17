"""Unload the local VLM so a cold-start measurement is honest, not accidental."""

from __future__ import annotations

import httpx

response = httpx.post(
    "http://127.0.0.1:11434/api/generate",
    json={"model": "qwen2.5vl:3b", "keep_alive": 0},
    timeout=30.0,
)
print(response.status_code, response.text[:200])
tags = httpx.get("http://127.0.0.1:11434/api/ps", timeout=10.0).json()
print("loaded models after unload:", tags)
