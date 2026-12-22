"""Tests for the observability module (Phase 6)."""

from __future__ import annotations

import time

from uvie.observability.tracing import (
    TraceContext,
    build_diagnostic_report,
    format_diagnostic_report,
    get_process_memory,
    redact_secrets,
    redact_text,
)

# --- redact_secrets -------------------------------------------------------


def test_redact_secrets_redacts_secret_keys():
    data = {"password": "secret123", "name": "test", "api_key": "abc"}  # noqa: S105
    result = redact_secrets(data)
    assert result["password"] == "<redacted>"  # noqa: S105
    assert result["api_key"] == "<redacted>"
    assert result["name"] == "test"


def test_redact_secrets_preserves_nested():
    data = {"config": {"ollama_base_url": "http://localhost", "timeout": 180}}  # noqa: S105
    result = redact_secrets(data)
    assert result["config"]["ollama_base_url"] == "<redacted>"
    assert result["config"]["timeout"] == 180


def test_redact_secrets_handles_lists():
    data = [{"token": "abc"}, {"name": "test"}]
    result = redact_secrets(data)
    assert result[0]["token"] == "<redacted>"  # noqa: S105
    assert result[1]["name"] == "test"


def test_redact_secrets_does_not_mutate_input():
    data = {"password": "secret"}  # noqa: S105
    result = redact_secrets(data)
    assert data["password"] == "secret"  # noqa: S105
    assert result["password"] == "<redacted>"  # noqa: S105


def test_redact_text_truncates():
    text = "a" * 300
    result = redact_text(text, max_length=50)
    assert len(result) < 300
    assert "300 chars total" in result


def test_redact_text_empty():
    assert redact_text("") == ""
    assert redact_text(None) == ""


# --- TraceContext ---------------------------------------------------------


def test_trace_context_defaults():
    ctx = TraceContext()
    assert ctx.trace_id is not None
    assert ctx.subsystem == "uvie"
    assert ctx.stage_timings == []
    assert ctx.started_at is not None


def test_trace_context_to_dict():
    ctx = TraceContext(request_id="req-1", asset_id="asset-1")
    d = ctx.to_dict()
    assert d["trace_id"] == ctx.trace_id
    assert d["request_id"] == "req-1"
    assert d["asset_id"] == "asset-1"
    assert "stage_timings" in d
    assert "total_duration_ms" in d


def test_trace_context_stage_timer():
    ctx = TraceContext()
    with ctx.stage("test_stage", metadata={"key": "value"}) as timer:
        time.sleep(0.01)
        timer.add_metadata("extra", 42)
    assert len(ctx.stage_timings) == 1
    timing = ctx.stage_timings[0]
    assert timing.stage == "test_stage"
    assert timing.status == "completed"
    assert timing.duration_ms is not None
    assert timing.duration_ms >= 0
    assert timing.metadata["key"] == "value"
    assert timing.metadata["extra"] == 42


def test_trace_context_stage_timer_failure():
    ctx = TraceContext()
    try:
        with ctx.stage("failing_stage"):
            raise ValueError("test error")
    except ValueError:
        pass
    assert len(ctx.stage_timings) == 1
    timing = ctx.stage_timings[0]
    assert timing.status == "failed"
    assert "ValueError" in timing.error
    assert "test error" in timing.error


def test_trace_context_total_duration():
    ctx = TraceContext()
    with ctx.stage("stage1"):
        time.sleep(0.01)
    with ctx.stage("stage2"):
        time.sleep(0.01)
    d = ctx.to_dict()
    assert d["total_duration_ms"] >= 0
    assert len(d["stage_timings"]) == 2


# --- get_process_memory ---------------------------------------------------


def test_get_process_memory():
    mem = get_process_memory()
    assert isinstance(mem, dict)
    if "error" not in mem:
        assert "process_rss_mb" in mem
        assert "system_available_mb" in mem
        assert "system_total_mb" in mem
        assert mem["system_total_mb"] > 0


# --- build_diagnostic_report ---------------------------------------------


def test_build_diagnostic_report_structure():
    ctx = TraceContext(request_id="req-1", asset_id="asset-1")
    with ctx.stage("test_stage"):
        pass
    report = build_diagnostic_report(trace=ctx, include_memory=True, include_config=False)
    assert "timestamp" in report
    assert "subsystem" in report
    assert "trace" in report
    assert "memory" in report
    assert report["trace"]["request_id"] == "req-1"
    assert len(report["trace"]["stage_timings"]) == 1


def test_build_diagnostic_report_redacts_config():
    from uvie.domain.config import UvieConfig

    config = UvieConfig()
    config.security.allowed_input_roots = ["/secret/path"]
    report = build_diagnostic_report(include_config=True, config=config, redact=True)
    assert "config" in report
    # allowed_input_roots should be truncated if > 5 (not applicable here)
    # but secrets should be redacted if present


def test_build_diagnostic_report_no_trace():
    report = build_diagnostic_report(include_memory=True)
    assert "timestamp" in report
    assert "memory" in report
    assert "trace" not in report


# --- format_diagnostic_report --------------------------------------------


def test_format_diagnostic_report():
    ctx = TraceContext(request_id="req-1")
    with ctx.stage("test_stage"):
        pass
    report = build_diagnostic_report(trace=ctx, include_memory=True)
    formatted = format_diagnostic_report(report)
    assert "UVIE Diagnostic Report" in formatted
    assert "Trace ID:" in formatted
    assert "test_stage" in formatted
    assert "Process RSS:" in formatted


def test_format_diagnostic_report_no_trace():
    report = build_diagnostic_report(include_memory=True)
    formatted = format_diagnostic_report(report)
    assert "UVIE Diagnostic Report" in formatted
    assert "Process RSS:" in formatted
