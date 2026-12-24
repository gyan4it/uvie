"""Simple fingerprint-based cache for reusable perception results."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


class CacheManager:
    """Cache deterministic stage results keyed by input/config fingerprints."""

    def __init__(self, cache_dir: str | Path) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def fingerprint(*parts: Any) -> str:
        joined = "|".join(str(p) for p in parts)
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        # Defensive: ensure the key cannot escape the cache directory.
        # Normal keys are SHA-256 hexdigests (64 hex chars). Reject anything
        # that looks like a path traversal attempt.
        if ".." in key or "/" in key or "\\" in key or "\x00" in key:
            raise ValueError(f"Invalid cache key: {key!r}")
        safe_key = Path(key).name
        if safe_key != key:
            raise ValueError(f"Invalid cache key: {key!r}")
        return self.cache_dir / f"{safe_key}.json"

    def get(self, key: str) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def put(self, key: str, value: Any) -> None:
        self._path(key).write_text(json.dumps(value, default=str), encoding="utf-8")

    def invalidate(self, key: str) -> bool:
        path = self._path(key)
        if path.exists():
            path.unlink()
            return True
        return False
