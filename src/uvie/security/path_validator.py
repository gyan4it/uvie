"""Security layer: path validation, allowed roots, traversal rejection."""

from __future__ import annotations

import os
from pathlib import Path

from uvie.domain.errors import lookup_error


class PathSecurityError(Exception):
    """Raised when a media path violates security policy."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def resolve_allowed_path(
    path: str | os.PathLike[str],
    allowed_roots: list[str] | os.PathLike[str] | None = None,
) -> Path:
    """Resolve and validate a media path against allowed input roots.

    Rejects path traversal, device paths, unexpected symlinks, and paths
    outside the configured allowed roots.

    Args:
        path: The user-supplied media path.
        allowed_roots: List of allowed directory roots. When None or empty,
            every path is rejected (default-deny).

    Returns:
        A resolved, absolute :class:`Path` within an allowed root.

    Raises:
        PathSecurityError: If the path is not allowed or is unsafe.
    """
    if not path:
        raise PathSecurityError(
            lookup_error("PATH_NOT_ALLOWED").code,
            "No media path supplied.",
        )

    roots = _normalize_roots(allowed_roots)
    if not roots:
        raise PathSecurityError(
            lookup_error("PATH_NOT_ALLOWED").code,
            "No allowed input roots configured.",
        )

    raw = os.path.expanduser(str(path))
    raw_path = Path(raw)

    # Reject device paths (e.g. \\.\C: or \\?\C:) and UNC shares.
    if _is_device_or_unc_path(raw_path):
        raise PathSecurityError(
            lookup_error("PATH_NOT_ALLOWED").code,
            "Device or UNC paths are not allowed.",
        )

    # Resolve to an absolute path, following symlinks for existence checks
    # but keeping the resolved real path for root comparison.
    try:
        resolved = raw_path.resolve(strict=False)
    except (OSError, RuntimeError) as exc:
        raise PathSecurityError(
            lookup_error("PATH_NOT_ALLOWED").code,
            f"Cannot resolve path: {exc}",
        ) from exc

    # Reject paths that escape any allowed root.
    for root in roots:
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue

    raise PathSecurityError(
        lookup_error("PATH_NOT_ALLOWED").code,
        "Path is outside the configured allowed input roots.",
    )


def _normalize_roots(
    allowed_roots: list[str] | os.PathLike[str] | None,
) -> list[Path]:
    roots: list[Path] = []
    if allowed_roots is None:
        return roots
    if isinstance(allowed_roots, (str, os.PathLike)):
        allowed_roots = [str(allowed_roots)]
    for root in allowed_roots:
        try:
            roots.append(Path(str(root)).resolve(strict=False))
        except (OSError, RuntimeError):
            continue
    return roots


def _is_device_or_unc_path(path: Path) -> bool:
    parts = path.parts
    if not parts:
        return False
    first = parts[0]
    # Windows device paths: \\.\..., \\?\...
    if first.startswith("\\\\.\\") or first.startswith("\\\\?\\"):
        return True
    # UNC share: \\server\share...
    if len(parts) >= 2 and first.startswith("\\\\"):
        return True
    return False


def is_path_within_root(path: Path, root: Path) -> bool:
    """Return True if ``path`` is within ``root``."""
    try:
        path.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except ValueError:
        return False
