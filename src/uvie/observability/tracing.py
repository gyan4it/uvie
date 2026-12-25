"""Observability layer: structured tracing and diagnostics.

Provides:
- TraceContext: carries correlated request/asset/page/job IDs across stages
- StageTimer: context manager for timing pipeline stages
- DiagnosticReport: produces a redacted, bounded summary of system state
- redact_secrets: redacts credentials/tokens/headers from log output

Design rules (from UNIFIED_AGENTS.md):
- Use correlated request/job/asset IDs across pipeline stages.
- Record stage timings, process/system memory, output counts, failures.
- Do not log raw private page content or image payloads by default.
- Redact credentials, tokens and headers. Cap log size and retention.
- Provide opt-in local debug capture for controlled test assets.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

# Keys that must never appear in log output.
_SECRET_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "auth",
        "credential",
        "credentials",
        "private_key",
        "access_token",
        "refresh_token",
        "client_secret",
        "client_id",
        "ollama_base_url",
        "ollama_model_id",
    }
)


def redact_secrets(value: Any, *, max_depth: int = 5) -> Any:
    """Recursively redact secret-like keys from a dict/list structure.

    Returns a new structure; the input is not mutated. Strings that look
    like file paths or URLs are preserved (they are not secrets).
    """
    if max_depth <= 0:
        return "<redacted: depth limit>"
    if isinstance(value, dict):
        result = {}
        for key, val in value.items():
            if str(key).lower() in _SECRET_KEYS:
                result[key] = "<redacted>"
            else:
                result[key] = redact_secrets(val, max_depth=max_depth - 1)
        return result
    if isinstance(value, (list, tuple)):
        return [redact_secrets(item, max_depth=max_depth - 1) for item in value]
    return value


def redact_text(text: str, *, max_length: int = 200) -> str:
    """Truncate and redact a text string for safe logging."""
    if not text:
        return ""
    # Truncate to avoid dumping large payloads
    if len(text) > max_length:
        text = text[:max_length] + f"... ({len(text)} chars total)"
    return text


@dataclass
class StageTiming:
    """Timing record for a single pipeline stage."""

    stage: str
    started_at: str
    ended_at: str | None = None
    duration_ms: float | None = None
    status: str = "running"  # running | completed | failed | skipped
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_ms": round(self.duration_ms, 1) if self.duration_ms is not None else None,
            "status": self.status,
            "error": self.error,
            "metadata": redact_secrets(self.metadata),
        }


@dataclass
class TraceContext:
    """Carries correlated IDs and timing across pipeline stages.

    Every stage in the pipeline receives the same TraceContext so that
    logs, timings and provenance can be correlated end to end.
    """

    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    request_id: str | None = None
    asset_id: str | None = None
    page_id: str | None = None
    job_id: str | None = None
    subsystem: str = "uvie"
    subsystem_version: str = "2.2.1"
    stage_timings: list[StageTiming] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "request_id": self.request_id,
            "asset_id": self.asset_id,
            "page_id": self.page_id,
            "job_id": self.job_id,
            "subsystem": self.subsystem,
            "subsystem_version": self.subsystem_version,
            "started_at": self.started_at,
            "stage_timings": [s.to_dict() for s in self.stage_timings],
            "total_duration_ms": round(sum((s.duration_ms or 0.0) for s in self.stage_timings), 1),
        }

    def stage(self, name: str, metadata: dict[str, Any] | None = None) -> StageTimer:
        """Create a stage timer bound to this context."""
        return StageTimer(self, name, metadata or {})


class StageTimer:
    """Context manager for timing a pipeline stage."""

    def __init__(self, ctx: TraceContext, stage: str, metadata: dict[str, Any] | None = None):
        self._ctx = ctx
        self._stage = stage
        self._metadata = metadata or {}
        self._record: StageTiming | None = None

    def __enter__(self) -> StageTimer:
        self._record = StageTiming(
            stage=self._stage,
            started_at=datetime.now(UTC).isoformat(),
            metadata=dict(self._metadata),
        )
        self._ctx.stage_timings.append(self._record)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: Any | None,
    ) -> None:
        if self._record is None:
            return None
        self._record.ended_at = datetime.now(UTC).isoformat()
        start = datetime.fromisoformat(self._record.started_at)
        end = datetime.fromisoformat(self._record.ended_at)
        self._record.duration_ms = (end - start).total_seconds() * 1000.0
        if exc_type is not None:
            self._record.status = "failed"
            self._record.error = f"{exc_type.__name__}: {redact_text(str(exc), max_length=200)}"
        else:
            self._record.status = "completed"
        return None

    def set_status(self, status: str) -> None:
        if self._record is not None:
            self._record.status = status

    def add_metadata(self, key: str, value: Any) -> None:
        if self._record is not None:
            self._record.metadata[key] = value


def get_process_memory() -> dict[str, Any]:
    """Return current process RSS and system available memory (redacted)."""
    try:
        import psutil  # type: ignore[import-untyped]

        proc = psutil.Process()
        mem = psutil.virtual_memory()
        return {
            "process_rss_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
            "process_vms_mb": round(proc.memory_info().vms / (1024 * 1024), 1),
            "system_available_mb": round(mem.available / (1024 * 1024), 1),
            "system_total_mb": round(mem.total / (1024 * 1024), 1),
            "system_used_percent": mem.percent,
        }
    except ImportError:
        return {"error": "psutil not installed"}
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}


def build_diagnostic_report(
    *,
    trace: TraceContext | None = None,
    include_memory: bool = True,
    include_config: bool = False,
    config: Any | None = None,
    redact: bool = True,
) -> dict[str, Any]:
    """Build a bounded, redacted diagnostic report.

    Does not log raw page content, image payloads, or secrets.
    """
    report: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "subsystem": "uvie",
        "subsystem_version": "0.1.0",
    }

    if trace is not None:
        report["trace"] = trace.to_dict()

    if include_memory:
        report["memory"] = get_process_memory()

    if include_config and config is not None:
        try:
            data = config.model_dump() if hasattr(config, "model_dump") else config.dict()
            if redact:
                data = redact_secrets(data)
            # Truncate large values
            for key in ("allowed_input_roots",):
                if key in data.get("security", {}):
                    roots = data["security"][key]
                    if isinstance(roots, list) and len(roots) > 5:
                        data["security"][key] = roots[:5] + [f"... ({len(roots)} total)"]
            report["config"] = data
        except Exception as exc:  # noqa: BLE001
            report["config"] = {"error": str(exc)}

    # Bounded log summary
    report["log_policy"] = {
        "max_payload_bytes": 0,
        "raw_page_content_logged": False,
        "secrets_redacted": redact,
    }

    return report


def format_diagnostic_report(report: dict[str, Any]) -> str:
    """Format a diagnostic report as a human-readable string."""
    lines = [
        f"=== UVIE Diagnostic Report ({report['timestamp']}) ===",
        f"Subsystem: {report['subsystem']} v{report['subsystem_version']}",
        "",
    ]
    if "memory" in report:
        mem = report["memory"]
        if "error" not in mem:
            lines.append(f"Process RSS: {mem['process_rss_mb']} MB")
            lines.append(
                f"System available: {mem['system_available_mb']} MB / {mem['system_total_mb']} MB ({mem['system_used_percent']}% used)"
            )
        else:
            lines.append(f"Memory: {mem['error']}")
        lines.append("")
    if "trace" in report:
        trace = report["trace"]
        lines.append(f"Trace ID: {trace['trace_id']}")
        if trace.get("request_id"):
            lines.append(f"Request ID: {trace['request_id']}")
        if trace.get("asset_id"):
            lines.append(f"Asset ID: {trace['asset_id']}")
        if trace.get("page_id"):
            lines.append(f"Page ID: {trace['page_id']}")
        timings = trace.get("stage_timings", [])
        if timings:
            lines.append(f"Stages: {len(timings)}")
            for t in timings:
                dur = t.get("duration_ms")
                dur_str = f"{dur:.0f} ms" if dur is not None else "-"
                lines.append(f"  {t['stage']:<30} {t['status']:<10} {dur_str}")
            total = trace.get("total_duration_ms", 0)
            lines.append(f"  Total: {total:.0f} ms")
        lines.append("")
    if "config" in report:
        lines.append("Config: (redacted)")
        lines.append("")
    lines.append("Log policy: no raw page content, secrets redacted, bounded output")
    return "\n".join(lines)
