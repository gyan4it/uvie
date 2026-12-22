"""Tests for resource_gate (Phase 5)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from uvie.application.resource_gate import check_ram_available, check_ram_or_raise, ram_status


def test_check_ram_available_returns_tuple():
    ok, msg = check_ram_available(min_free_mb=1)
    assert isinstance(ok, bool)
    assert isinstance(msg, str)
    assert len(msg) > 0


def test_check_ram_available_with_high_threshold():
    # With a very high threshold, should return False on this machine
    ok, msg = check_ram_available(min_free_mb=999999)
    assert ok is False
    assert "CRITICAL" in msg


def test_check_ram_available_with_low_threshold():
    ok, msg = check_ram_available(min_free_mb=1)
    assert ok is True


def test_check_ram_or_raise_does_not_raise_when_ok():
    check_ram_or_raise(min_free_mb=1)  # should not raise


def test_check_ram_or_raise_raises_when_critical():
    try:
        check_ram_or_raise(min_free_mb=999999)
        raise AssertionError("should have raised")
    except RuntimeError as exc:
        assert "CRITICAL" in str(exc)


def test_ram_status_returns_dict():
    status = ram_status()
    assert isinstance(status, dict)
    assert "available_mb" in status
    assert "total_mb" in status
    assert "used_percent" in status
    assert "ok" in status
    assert "critical" in status
    assert status["total_mb"] > 0
