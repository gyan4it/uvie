"""Regression tests for allowed-input-root configuration (Phase 16.2 Step 2).

The Phase 16.1 report flagged a discrepancy between ``UVIE_ALLOWED_INPUT_ROOTS``
and ``UVIE_SECURITY__ALLOWED_INPUT_ROOTS``. Both names must work, the canonical
one must win, and ``uvie doctor`` must report the effective configuration.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pytest

from uvie.application.config_loader import (
    accepted_root_env_names,
    load_config,
    parse_roots,
)


@pytest.fixture(autouse=True)
def _clear_uvie_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "UVIE_ALLOWED_INPUT_ROOTS",
        "UVIE_SECURITY__ALLOWED_INPUT_ROOTS",
    ):
        monkeypatch.delenv(name, raising=False)


def test_legacy_single_underscore_env_var_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UVIE_ALLOWED_INPUT_ROOTS", r"C:\UVIE\workspace")
    config = load_config(None)
    assert config.security.allowed_input_roots == [r"C:\UVIE\workspace"]


def test_canonical_double_underscore_env_var_is_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UVIE_SECURITY__ALLOWED_INPUT_ROOTS", r'["C:\\UVIE\\workspace"]')
    config = load_config(None)
    assert config.security.allowed_input_roots == [r"C:\UVIE\workspace"]


def test_canonical_name_wins_when_both_are_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UVIE_ALLOWED_INPUT_ROOTS", r"C:\legacy")
    monkeypatch.setenv("UVIE_SECURITY__ALLOWED_INPUT_ROOTS", r'["C:\\canonical"]')
    config = load_config(None)
    assert config.security.allowed_input_roots == [r"C:\canonical"]


def test_yaml_roots_still_work_and_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        "security:\n  allowed_input_roots:\n    - C:/from-yaml\n", encoding="utf-8"
    )
    assert load_config(config_file).security.allowed_input_roots == ["C:/from-yaml"]

    monkeypatch.setenv("UVIE_SECURITY__ALLOWED_INPUT_ROOTS", '["C:/from-env"]')
    assert load_config(config_file).security.allowed_input_roots == ["C:/from-env"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", []),
        ("   ", []),
        (r"C:\one", [r"C:\one"]),
        (r"C:\one;C:\two", [r"C:\one", r"C:\two"]),
        (r"C:\one,C:\two", [r"C:\one", r"C:\two"]),
        ('["C:\\\\one", "C:\\\\two"]', [r"C:\one", r"C:\two"]),
        ("C:/one; C:/two ", ["C:/one", "C:/two"]),
    ],
)
def test_parse_roots_accepts_documented_formats(raw: str, expected: list[str]) -> None:
    assert parse_roots(raw) == expected


def test_accepted_root_env_names_reports_only_set_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert accepted_root_env_names() == {}
    monkeypatch.setenv("UVIE_ALLOWED_INPUT_ROOTS", "C:/legacy")
    assert accepted_root_env_names() == {"UVIE_ALLOWED_INPUT_ROOTS": "C:/legacy"}


def test_doctor_reports_effective_configuration(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from uvie.cli import cmd_doctor

    monkeypatch.setenv("UVIE_ALLOWED_INPUT_ROOTS", "C:/UVIE/workspace")
    exit_code = cmd_doctor(argparse.Namespace(config=None, json=True))
    assert exit_code == 0

    payload = json.loads(capsys.readouterr().out)
    assert payload["allowed_roots"] == ["C:/UVIE/workspace"]
    assert payload["allowed_roots_env_vars_set"] == {
        "UVIE_ALLOWED_INPUT_ROOTS": "C:/UVIE/workspace"
    }
    assert any(
        "UVIE_SECURITY__ALLOWED_INPUT_ROOTS" in name
        for name in payload["allowed_roots_accepted_names"]
    )
    assert payload["path_validation"] == "ok"


def test_doctor_reports_no_roots_when_unset(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from uvie.cli import cmd_doctor

    exit_code = cmd_doctor(argparse.Namespace(config=None, json=True))
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["allowed_roots"] == []
    assert payload["allowed_roots_env_vars_set"] == {}
    assert payload["path_validation"] == "no roots configured"
