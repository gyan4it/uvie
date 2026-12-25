"""Unit tests for D4 runtime diagnostics and lifecycle helpers."""

from __future__ import annotations

from typing import Any

import httpx

from uvie.application.ollama_model_service import OllamaModelService
from uvie.application.runtime_diagnostics import (
    RuntimeDiagnosticReport,
    RuntimeDiagnosticsService,
)
from uvie.domain.config import UvieConfig


def _service(status: str = "ready") -> OllamaModelService:
    service = OllamaModelService(
        base_url="http://127.0.0.1:11434",
        vision_model_id="qwen2.5-vl:3b",
        executable_lookup=lambda: "ollama",
    )
    # Replace probe with a deterministic stub for all statuses.
    service.probe = lambda: _status(status)  # type: ignore[assignment]
    return service


def _status(status: str) -> Any:
    from uvie.application.ollama_model_service import OllamaModelStatus

    return OllamaModelStatus(
        status=status,
        base_url="http://127.0.0.1:11434",
        model_id="qwen2.5-vl:3b",
        server_reachable=status not in ("not_installed", "not_running", "not_configured"),
        ollama_installed=status != "not_installed",
        model_available=status in ("ready", "incompatible", "capability_unknown"),
        vision_capability="supported" if status == "ready" else "unknown",
        text_model_id="qwen2.5-vl:3b",
        text_model_available=True,
        message=status,
    )


def test_runtime_diagnostics_reports_ok_for_ready_service() -> None:
    service = _service("ready")
    config = UvieConfig(security={"allowed_input_roots": ["C:/UVIE/workspace"]})
    report = RuntimeDiagnosticsService(
        config, ollama_service=service, ram_check=lambda _minimum: (True, "OK")
    ).diagnose()
    assert isinstance(report, RuntimeDiagnosticReport)
    assert report.overall_status == "ok"
    assert report.exit_code == 0
    assert any(check.name == "ollama" and check.severity == "INFO" for check in report.checks)


def test_runtime_diagnostics_reports_degraded_for_missing_model() -> None:
    service = _service("model_missing")
    config = UvieConfig(security={"allowed_input_roots": ["C:/UVIE/workspace"]})
    report = RuntimeDiagnosticsService(
        config, ollama_service=service, ram_check=lambda _minimum: (True, "OK")
    ).diagnose()
    assert report.overall_status == "degraded"
    assert report.exit_code == 0
    ollama = next(check for check in report.checks if check.name == "ollama")
    assert ollama.severity == "WARNING"


def test_runtime_diagnostics_reports_error_for_incompatible_model() -> None:
    service = _service("incompatible")
    report = RuntimeDiagnosticsService(UvieConfig(), ollama_service=service).diagnose()
    assert report.overall_status == "error"
    assert report.exit_code == 1


def test_runtime_diagnostics_missing_roots_and_temp_storage() -> None:
    report = RuntimeDiagnosticsService(
        UvieConfig(), temp_root=__import__("pathlib").Path("/definitely/missing/path")
    ).diagnose()
    assert any(
        check.name == "allowed_input_roots" and check.severity == "WARNING"
        for check in report.checks
    )
    assert any(check.name == "temporary_storage" for check in report.checks)


def test_runtime_diagnostics_to_dict() -> None:
    report = RuntimeDiagnosticsService(UvieConfig()).to_dict()
    assert "overall_status" in report
    assert "checks" in report
    assert isinstance(report["checks"], list)


def test_request_options_are_passed_to_ollama_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = __import__("json").loads(request.content)
        assert body["temperature"] == 0.2
        assert body["stream"] is False
        return httpx.Response(200, json={"response": "ok", "total_duration": 1000000})

    from uvie.adapters.models.ollama_adapter import OllamaAdapter

    adapter = OllamaAdapter(
        base_url="http://127.0.0.1:11434",
        model_id="qwen2.5-vl:3b",
        request_options={"temperature": 0.2},
    )
    adapter._client = httpx.Client(
        base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(handler)
    )

    # Use a real tiny file instead.
    import tempfile
    from pathlib import Path

    from uvie.domain.models import MediaAsset

    tmp = Path(tempfile.mkdtemp()) / "img.png"
    tmp.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 10)
    asset = MediaAsset(source_name="img.png", mime_type="image/png", storage_ref=str(tmp))
    observation = adapter.analyze_image(asset, "Describe it.", {})
    assert observation.summary == "ok"
    adapter.close()
