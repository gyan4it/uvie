"""Benchmark report generation for UVIE P14 evaluation.

Produces a repeatable Markdown report including hardware, model, runtime,
resolution and settings as required by the phase plan acceptance criteria.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uvie.evaluation.harness import EvalSuiteResult


def generate_markdown_report(suite: EvalSuiteResult, output_path: str) -> None:
    """Write a Markdown benchmark report for the given suite result."""
    lines: list[str] = []

    lines.append(f"# UVIE Benchmark Report — {suite.suite_name}")
    lines.append("")
    lines.append(f"Run ID: {suite.run_id}")
    lines.append(f"Started (UTC): {suite.started_utc}")
    lines.append(f"Completed (UTC): {suite.completed_utc}")
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Total cases: {suite.total_cases}")
    lines.append(f"- Passed: {suite.passed_cases}")
    lines.append(f"- Pass rate: {suite.pass_rate:.1%}")
    lines.append(f"- Total latency (ms): {suite.total_latency_ms:.2f}")
    lines.append("")

    lines.append("## Hardware")
    lines.append("")
    for key, value in suite.hardware.items():
        lines.append(f"- {key}: {value}")
    lines.append(f"- Python: {suite.python_version}")
    lines.append("")

    lines.append("## Results by Category")
    lines.append("")
    categories: dict[str, list[Any]] = {}
    for result in suite.results:
        categories.setdefault(result.category, []).append(result)
    for category, results in sorted(categories.items()):
        passed = sum(1 for r in results if r.passed)
        lines.append(f"### {category}")
        lines.append("")
        lines.append(f"- Cases: {len(results)}")
        lines.append(f"- Passed: {passed}")
        lines.append(f"- Pass rate: {passed / len(results):.1%}")
        lines.append("")

    lines.append("## Detailed Results")
    lines.append("")
    lines.append("| Case ID | Name | Category | Passed | Latency (ms) | Requires Model | Error |")
    lines.append("|---------|------|----------|--------|--------------|----------------|-------|")
    for result in suite.results:
        error = (result.error or "").replace("|", "\\|")
        lines.append(
            f"| {result.case_id} | {result.name} | {result.category} | "
            f"{result.passed} | {result.latency_ms:.2f} | "
            f"{result.requires_model} | {error} |"
        )
    lines.append("")

    lines.append("## Metrics Detail")
    lines.append("")
    for result in suite.results:
        lines.append(f"### {result.case_id} — {result.name}")
        lines.append("")
        if result.metrics:
            lines.append("```json")
            lines.append(json.dumps(result.metrics, indent=2))
            lines.append("```")
        lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append("- Deterministic metrics (colour, layout, pixel) do not require a model.")
    lines.append("- Real-model semantic evaluation cases are skipped when no VLM is configured.")
    lines.append(
        "- Thresholds are established from baseline data; see individual metric tolerances."
    )
    lines.append("")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text("\n".join(lines), encoding="utf-8")


def generate_json_report(suite: EvalSuiteResult, output_path: str) -> None:
    """Write the suite result as JSON to ``output_path``."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(suite.to_dict(), indent=2), encoding="utf-8")
