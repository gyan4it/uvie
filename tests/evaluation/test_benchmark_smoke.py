"""Smoke test for the benchmark runner (deterministic cases only)."""

import tempfile
from pathlib import Path

import pytest
from benchmarks.run_benchmark import build_suite


@pytest.mark.evaluation
def test_benchmark_smoke() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        harness = build_suite(Path(tmp) / "fixtures")
        suite = harness.run(skip_model=True)
    assert suite.total_cases >= 8
    assert suite.pass_rate == 1.0, suite.to_dict()
