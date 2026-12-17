from pathlib import Path

import pytest

from uvie.security.project_roots import ProjectRootRegistry


def test_register_and_list(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    registry = ProjectRootRegistry()
    resolved = registry.register(root)
    assert resolved == root.resolve()
    assert registry.is_registered(root)
    assert root.resolve() in registry.roots()


def test_register_missing_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ProjectRootRegistry().register(tmp_path / "missing")


def test_register_file_raises(tmp_path: Path) -> None:
    f = tmp_path / "file.txt"
    f.write_text("x")
    with pytest.raises(ValueError):
        ProjectRootRegistry().register(f)


def test_unregister(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    registry = ProjectRootRegistry([str(root)])
    registry.unregister(root)
    assert not registry.is_registered(root)
