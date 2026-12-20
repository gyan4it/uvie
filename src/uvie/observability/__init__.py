"""Observability layer: structured logging, tracing and diagnostics."""

from uvie.observability.tracing import (
    StageTimer,
    StageTiming,
    TraceContext,
    build_diagnostic_report,
    format_diagnostic_report,
    get_process_memory,
    redact_secrets,
    redact_text,
)

__all__ = [
    "StageTiming",
    "StageTimer",
    "TraceContext",
    "build_diagnostic_report",
    "format_diagnostic_report",
    "get_process_memory",
    "redact_secrets",
    "redact_text",
]
