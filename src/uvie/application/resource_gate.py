"""Resource gate: lightweight RAM precheck for heavy workflows.

UVIE has no browser sensors (those are LiGeo's). The dominant heavy
resource in UVIE is the VLM (Ollama) which can consume 3+ GB of RAM.
This module provides a simple precheck that refuses to start heavy work
when free RAM is below a threshold, preventing machine freezes.

Uses psutil (available: 7.2.2). Falls back gracefully when psutil is
not installed.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

try:
    import psutil  # type: ignore[import-untyped]
except ImportError:  # pragma: no cover - psutil optional
    psutil = None


def check_ram_available(min_free_mb: int = 1000) -> tuple[bool, str]:
    """Return (ok, message) indicating whether enough RAM is free.

    Thresholds (consistent with the machine's health guardrails):
      - free < 1000 MB  -> critical, stop
      - free < 1500 MB  -> caution, warn but allow
      - free >= 1500 MB -> ok

    When psutil is not installed, the check is skipped (returns True)
    so it never blocks work on a machine without psutil.
    """
    if psutil is None:
        return True, "psutil not installed; RAM precheck skipped"

    try:
        mem = psutil.virtual_memory()
        free_mb = mem.available / (1024 * 1024)
        total_mb = mem.total / (1024 * 1024)
        used_pct = mem.percent
    except Exception as exc:  # noqa: BLE001
        return True, f"RAM check failed ({exc}); proceeding anyway"

    if free_mb < min_free_mb:
        return False, (
            f"CRITICAL: only {free_mb:.0f} MB free of {total_mb:.0f} MB "
            f"({used_pct:.0f}% used). Below minimum {min_free_mb} MB. "
            "Stop heavy work, free memory first."
        )
    if free_mb < 1500:
        return True, (
            f"CAUTION: {free_mb:.0f} MB free of {total_mb:.0f} MB "
            f"({used_pct:.0f}% used). Below 1500 MB threshold; "
            "heavy work may cause paging."
        )
    return True, f"OK: {free_mb:.0f} MB free of {total_mb:.0f} MB ({used_pct:.0f}% used)"


def check_ram_or_raise(min_free_mb: int = 1000) -> None:
    """Raise RuntimeError if free RAM is below the critical threshold."""
    ok, msg = check_ram_available(min_free_mb)
    if not ok:
        raise RuntimeError(msg)
    if "CAUTION" in msg:
        logger.warning(msg)


def ram_status() -> dict[str, Any]:
    """Return a dict with current RAM status for diagnostics."""
    if psutil is None:
        return {"available": False, "reason": "psutil not installed"}
    try:
        mem = psutil.virtual_memory()
        return {
            "available_mb": round(mem.available / (1024 * 1024), 1),
            "total_mb": round(mem.total / (1024 * 1024), 1),
            "used_percent": mem.percent,
            "ok": mem.available / (1024 * 1024) >= 1500,
            "critical": mem.available / (1024 * 1024) < 1000,
        }
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": str(exc)}
