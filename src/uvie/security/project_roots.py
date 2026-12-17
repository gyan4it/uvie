"""Project-root registration for secure input access."""

from __future__ import annotations

from pathlib import Path


class ProjectRootRegistry:
    """Track explicitly registered project input roots."""

    def __init__(self, roots: list[str] | None = None) -> None:
        self._roots: list[Path] = []
        for root in roots or []:
            self.register(root)

    def register(self, path: str | Path) -> Path:
        resolved = Path(path).resolve(strict=False)
        if not resolved.exists():
            raise ValueError(f"Project root does not exist: {resolved}")
        if not resolved.is_dir():
            raise ValueError(f"Project root is not a directory: {resolved}")
        if resolved not in self._roots:
            self._roots.append(resolved)
        return resolved

    def unregister(self, path: str | Path) -> None:
        resolved = Path(path).resolve(strict=False)
        self._roots = [r for r in self._roots if r != resolved]

    def roots(self) -> list[Path]:
        return list(self._roots)

    def is_registered(self, path: str | Path) -> bool:
        resolved = Path(path).resolve(strict=False)
        return any(resolved == r or resolved.is_relative_to(r) for r in self._roots)
