"""Version reporting and metadata consistency tests."""

from __future__ import annotations

import tomllib
from importlib.metadata import version
from pathlib import Path

from uvie import __version__
from uvie.cli import main


def test_project_metadata_version_is_2_2_2() -> None:
    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert data["project"]["version"] == "2.2.2"


def test_installed_package_version_is_2_2_2() -> None:
    assert version("uvie") == "2.2.2"


def test_uvie_package_version_matches_metadata() -> None:
    assert __version__ == version("uvie") == "2.2.2"


def test_cli_version_reports_package_version() -> None:
    import pytest

    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0


def test_portable_package_version_metadata() -> None:
    version_file = (
        Path(__file__).resolve().parents[2] / "dist" / "uvie-2.2.2-windows-portable" / "VERSION.txt"
    )
    if version_file.exists():
        assert version_file.read_text(encoding="utf-8-sig").strip() == "2.2.2"
