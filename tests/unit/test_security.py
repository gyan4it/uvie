"""Security tests: path validation, allowed roots, traversal rejection."""

import os
from pathlib import Path

import pytest

from uvie.security.path_validator import (
    PathSecurityError,
    is_path_within_root,
    resolve_allowed_path,
)


def test_resolve_allowed_path_within_root(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    target = allowed / "image.png"
    target.write_bytes(b"\x89PNG\r\n\x1a\n")

    resolved = resolve_allowed_path(str(target), [str(allowed)])
    assert resolved == target.resolve()


def test_resolve_path_traversal_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    # A path that escapes the allowed root via ..
    escape = allowed / ".." / ".." / "etc" / "passwd"

    with pytest.raises(PathSecurityError) as exc_info:
        resolve_allowed_path(str(escape), [str(allowed)])
    assert exc_info.value.code == "PATH_NOT_ALLOWED"


def test_resolve_empty_roots_rejects_all(tmp_path: Path) -> None:
    target = tmp_path / "image.png"
    target.write_bytes(b"\x89PNG\r\n\x1a\n")

    with pytest.raises(PathSecurityError) as exc_info:
        resolve_allowed_path(str(target), [])
    assert exc_info.value.code == "PATH_NOT_ALLOWED"


def test_resolve_none_roots_rejects_all(tmp_path: Path) -> None:
    target = tmp_path / "image.png"
    target.write_bytes(b"\x89PNG\r\n\x1a\n")

    with pytest.raises(PathSecurityError) as exc_info:
        resolve_allowed_path(str(target), None)
    assert exc_info.value.code == "PATH_NOT_ALLOWED"


def test_is_path_within_root() -> None:
    root = Path("/allowed")
    assert is_path_within_root(Path("/allowed/sub/image.png"), root)
    assert not is_path_within_root(Path("/other/image.png"), root)


def test_resolve_symlink_escape_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.png"
    secret.write_bytes(b"\x89PNG\r\n\x1a\n")

    link = allowed / "link.png"
    try:
        os.symlink(str(secret), str(link))
    except OSError:
        pytest.skip("Symlinks not supported in this environment")

    with pytest.raises(PathSecurityError) as exc_info:
        resolve_allowed_path(str(link), [str(allowed)])
    assert exc_info.value.code == "PATH_NOT_ALLOWED"


def test_resolve_nonexistent_path_does_not_crash(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    missing = allowed / "does_not_exist.png"

    # resolve(strict=False) should not crash; root check still applies.
    resolved = resolve_allowed_path(str(missing), [str(allowed)])
    assert resolved == missing.resolve()
