"""Storage layer: temporary media file lifecycle and cleanup."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TempFile:
    """A temporary file tracked for cleanup."""

    path: Path
    created_at: float = field(default_factory=lambda: __import__("time").time())
    cleaned: bool = False


class TempStore:
    """Manages temporary media and derived files with configurable retention.

    Temp files are created in a private directory and cleaned up after
    successful and failed requests according to retention settings.
    """

    def __init__(self, base_dir: str | Path | None = None, retention_minutes: int = 30) -> None:
        self.base_dir = Path(base_dir or tempfile.gettempdir()) / "uvie_temp"
        self.retention_seconds = retention_minutes * 60
        self._files: dict[str, TempFile] = {}
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def create_temp_file(self, suffix: str = "", prefix: str = "uvie_") -> TempFile:
        """Create a new temporary file and register it for cleanup."""
        fd, name = tempfile.mkstemp(suffix=suffix, prefix=prefix, dir=str(self.base_dir))
        os.close(fd)
        path = Path(name)
        temp_file = TempFile(path=path)
        self._files[str(path)] = temp_file
        return temp_file

    def register(self, path: str | Path) -> TempFile:
        """Register an existing temp file for lifecycle tracking."""
        p = Path(path)
        temp_file = TempFile(path=p)
        self._files[str(p)] = temp_file
        return temp_file

    def cleanup_file(self, temp_file: TempFile) -> None:
        """Remove a single tracked temp file if it still exists."""
        if temp_file.cleaned:
            return
        try:
            if temp_file.path.exists():
                temp_file.path.unlink()
        except OSError:
            pass
        temp_file.cleaned = True
        self._files.pop(str(temp_file.path), None)

    def cleanup_expired(self) -> int:
        """Remove all tracked temp files older than retention. Returns count removed."""
        import time

        now = time.time()
        removed = 0
        for temp_file in list(self._files.values()):
            if now - temp_file.created_at >= self.retention_seconds:
                self.cleanup_file(temp_file)
                removed += 1
        return removed

    def cleanup_all(self) -> int:
        """Remove all tracked temp files. Returns count removed."""
        removed = 0
        for temp_file in list(self._files.values()):
            self.cleanup_file(temp_file)
            removed += 1
        return removed


class MediaStorage:
    """Storage for media assets and derived processing artifacts.

    Keeps an internal storage_ref (never an unrestricted public path) and
    coordinates temp-file cleanup.
    """

    def __init__(self, temp_store: TempStore | None = None) -> None:
        self.temp_store = temp_store or TempStore()
        self._assets: dict[str, Any] = {}

    def register_asset(self, asset_id: str, metadata: dict[str, Any]) -> None:
        self._assets[asset_id] = metadata

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        return self._assets.get(asset_id)

    def cleanup(self) -> int:
        return self.temp_store.cleanup_all()
