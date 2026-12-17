"""Shared fixtures for UVIE evaluation tests."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def eval_output_dir(tmp_path: Path) -> Path:
    """Temporary directory for evaluation report output."""
    return tmp_path / "eval_reports"
