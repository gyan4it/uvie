"""Runtime diagnostics and lifecycle helpers for UVIE 2.2.1.

Diagnostics are on-demand and bounded. They do not perform continuous monitoring,
do not download models, and do not expose secrets or raw media content.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from uvie.application.ollama_model_service import OllamaModelService
from uvie.application.resource_gate import check_ram_available
from uvie.domain.config import UvieConfig


@dataclass(frozen=True)
class RuntimeDiagnosticCheck:
    """One bounded diagnostic result."""

    name: str
    severity: str
    status: str
    message: str
    remediation: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "severity": self.severity,
            "status": self.status,
            "message": self.message,
            "remediation": self.remediation,
            "details": self.details,
        }


@dataclass(frozen=True)
class RuntimeDiagnosticReport:
    """Aggregated runtime diagnostic report."""

    checks: list[RuntimeDiagnosticCheck]
    overall_status: str
    exit_code: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_status": self.overall_status,
            "exit_code": self.exit_code,
            "checks": [check.to_dict() for check in self.checks],
        }


class RuntimeDiagnosticsService:
    """Collect lightweight, on-demand runtime diagnostics."""

    def __init__(
        self,
        config: UvieConfig,
        *,
        ollama_service: OllamaModelService | None = None,
        ram_check: Any = check_ram_available,
        temp_root: Path | None = None,
    ) -> None:
        self._config = config
        self._ollama_service = ollama_service
        self._ram_check = ram_check
        self._temp_root = temp_root or Path(tempfile_root())

    def diagnose(self) -> RuntimeDiagnosticReport:
        checks: list[RuntimeDiagnosticCheck] = []

        python_version = (
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        )
        if (sys.version_info.major, sys.version_info.minor) in ((3, 11), (3, 12)):
            checks.append(
                RuntimeDiagnosticCheck(
                    "python_version",
                    "INFO",
                    "ok",
                    f"Python {python_version} is supported.",
                )
            )
        else:
            checks.append(
                RuntimeDiagnosticCheck(
                    "python_version",
                    "ERROR",
                    "unsupported",
                    f"Python {python_version} is not supported; use Python 3.11 or 3.12.",
                    remediation="Install a supported Python version.",
                )
            )

        try:
            self._config.model_validate(self._config.model_dump())
            checks.append(
                RuntimeDiagnosticCheck("configuration", "INFO", "ok", "Configuration is valid.")
            )
        except Exception as exc:  # noqa: BLE001
            checks.append(
                RuntimeDiagnosticCheck(
                    "configuration",
                    "ERROR",
                    "invalid",
                    f"Configuration validation failed: {type(exc).__name__}.",
                    remediation="Correct the configuration file or environment variables.",
                )
            )

        roots = self._config.security.allowed_input_roots
        if roots:
            checks.append(
                RuntimeDiagnosticCheck(
                    "allowed_input_roots",
                    "INFO",
                    "ok",
                    f"{len(roots)} allowed input root(s) configured.",
                )
            )
        else:
            checks.append(
                RuntimeDiagnosticCheck(
                    "allowed_input_roots",
                    "WARNING",
                    "missing",
                    "No allowed input roots are configured.",
                    remediation="Set UVIE_SECURITY__ALLOWED_INPUT_ROOTS or security.allowed_input_roots.",
                )
            )

        if self._ollama_service is None:
            checks.append(
                RuntimeDiagnosticCheck(
                    "ollama",
                    "WARNING",
                    "not_configured",
                    "Ollama service is not initialized.",
                    remediation="Use build_default_dependencies() to construct the application graph.",
                )
            )
        else:
            status = self._ollama_service.probe()
            severity = "INFO"
            if status.status in ("not_running", "model_missing", "capability_unknown"):
                severity = "WARNING"
            if status.status in ("incompatible",):
                severity = "ERROR"
            if status.status == "not_installed":
                severity = "INFO"
            checks.append(
                RuntimeDiagnosticCheck(
                    "ollama",
                    severity,
                    status.status,
                    status.message,
                    remediation=(
                        "Install Ollama and pull a compatible vision model."
                        if status.status in ("not_installed", "model_missing")
                        else None
                    ),
                    details=status.to_dict(),
                )
            )

        ram_ok, ram_message = self._ram_check(1000)
        if not ram_ok:
            checks.append(
                RuntimeDiagnosticCheck(
                    "resource_availability",
                    "ERROR",
                    "critical",
                    ram_message,
                    remediation="Free memory before running heavy PDF or VLM work.",
                )
            )
        elif "CAUTION" in ram_message:
            checks.append(
                RuntimeDiagnosticCheck(
                    "resource_availability",
                    "WARNING",
                    "caution",
                    ram_message,
                    remediation="Close non-essential applications before heavy work.",
                )
            )
        else:
            checks.append(
                RuntimeDiagnosticCheck(
                    "resource_availability",
                    "INFO",
                    "ok",
                    ram_message,
                )
            )

        try:
            self._temp_root.mkdir(parents=True, exist_ok=True)
            probe = self._temp_root / ".uvie_write_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            checks.append(
                RuntimeDiagnosticCheck(
                    "temporary_storage",
                    "INFO",
                    "ok",
                    "Temporary storage is writable.",
                )
            )
        except OSError as exc:
            checks.append(
                RuntimeDiagnosticCheck(
                    "temporary_storage",
                    "ERROR",
                    "unwritable",
                    f"Temporary storage is not writable: {type(exc).__name__}.",
                    remediation="Check permissions and disk space.",
                )
            )

        if self._config.models.ollama.model_id in ("", "CONFIGURE_AFTER_BENCHMARK"):
            checks.append(
                RuntimeDiagnosticCheck(
                    "model_configuration",
                    "INFO",
                    "not_configured",
                    "No VLM is configured; deterministic tools remain available.",
                    remediation="Configure models.ollama.model_id after benchmark and licence review.",
                )
            )
        else:
            checks.append(
                RuntimeDiagnosticCheck(
                    "model_configuration",
                    "INFO",
                    "configured",
                    "A VLM model ID is configured.",
                )
            )

        has_error = any(check.severity in ("ERROR", "CRITICAL") for check in checks)
        has_warning = any(check.severity == "WARNING" for check in checks)
        overall_status = "error" if has_error else ("degraded" if has_warning else "ok")
        exit_code = 1 if has_error else 0
        return RuntimeDiagnosticReport(
            checks=checks, overall_status=overall_status, exit_code=exit_code
        )

    def run(self) -> RuntimeDiagnosticReport:
        return self.diagnose()

    def to_dict(self) -> dict[str, Any]:
        return self.diagnose().to_dict()


def tempfile_root() -> str:
    import tempfile

    return str(Path(tempfile.gettempdir()) / "uvie_temp")


def create_runtime_diagnostics(config: UvieConfig, **kwargs: Any) -> RuntimeDiagnosticsService:
    return RuntimeDiagnosticsService(config, **kwargs)
