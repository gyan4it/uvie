import json
from pathlib import Path

import pytest

from uvie.cli import main


def test_doctor_returns_zero() -> None:
    assert main(["doctor"]) == 0


def test_config_show_returns_zero() -> None:
    assert main(["config", "show"]) == 0


def test_project_register_and_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "proj"
    root.mkdir()
    state_file = tmp_path / "project_roots.json"
    monkeypatch.setattr("uvie.cli._PROJECT_ROOTS_FILE", state_file)
    monkeypatch.setattr("uvie.cli._STATE_DIR", tmp_path)
    assert main(["project", "register", str(root)]) == 0
    assert main(["project", "list"]) == 0
    assert json.loads(state_file.read_text()) == [str(root.resolve())]


def test_analyze_image(tmp_path: Path) -> None:
    from PIL import Image

    img_path = tmp_path / "t.png"
    Image.new("RGB", (10, 10), color=(1, 2, 3)).save(img_path)
    assert main(["analyze", str(img_path)]) == 0


def test_compare_images(tmp_path: Path) -> None:
    from PIL import Image

    img_path = tmp_path / "t.png"
    Image.new("RGB", (10, 10), color=(1, 2, 3)).save(img_path)
    assert main(["compare", str(img_path), str(img_path)]) == 0


def test_unknown_command_returns_nonzero() -> None:
    # argparse calls sys.exit on error; catch SystemExit
    try:
        main(["frobnicate"])
    except SystemExit as exc:
        assert exc.code != 0
        return
    # If no exception, main should not return 0 for unknown.
    raise AssertionError()
