"""Central Ollama runtime detection and model capability validation.

This service owns the only Ollama HTTP client used by the default application
graph. :class:`OllamaAdapter` may share that client, avoiding duplicate
connections. All checks are on-demand so startup never blocks on a model server.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass(frozen=True)
class OllamaModelStatus:
    """Bounded, secret-free status for one Ollama model."""

    status: str
    base_url: str
    model_id: str
    server_reachable: bool
    ollama_installed: bool
    model_available: bool
    vision_capability: str
    text_model_id: str
    text_model_available: bool
    models: list[str] = field(default_factory=list)
    message: str = ""
    memory: dict[str, Any] | None = None

    @property
    def vision_capable(self) -> bool | None:
        if self.vision_capability == "supported":
            return True
        if self.vision_capability == "unsupported":
            return False
        return None

    @property
    def ready(self) -> bool:
        return self.status == "ready"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "base_url": self.base_url,
            "model_id": self.model_id,
            "server_reachable": self.server_reachable,
            "ollama_installed": self.ollama_installed,
            "model_available": self.model_available,
            "vision_capability": self.vision_capability,
            "vision_capable": self.vision_capable,
            "text_model_id": self.text_model_id,
            "text_model_available": self.text_model_available,
            "models": list(self.models),
            "message": self.message,
            "memory": self.memory,
        }


# Backward/alternate names for callers and tests.
OllamaRuntimeStatus = OllamaModelStatus


class OllamaModelService:
    """Detect Ollama availability and validate configured model capabilities."""

    def __init__(
        self,
        base_url: str,
        vision_model_id: str,
        *,
        text_model_id: str | None = None,
        timeout_seconds: int = 180,
        connection_timeout_seconds: int = 10,
        vision_capability: str = "unknown",
        client: httpx.Client | None = None,
        executable_lookup: Any = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._vision_model_id = vision_model_id or "CONFIGURE_AFTER_BENCHMARK"
        self._text_model_id = text_model_id or self._vision_model_id
        self._timeout_seconds = max(1, int(timeout_seconds))
        self._connection_timeout_seconds = max(1, int(connection_timeout_seconds))
        self._configured_capability = _normalise_capability(vision_capability)
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout_seconds, connect=self._connection_timeout_seconds),
        )
        self._executable_lookup = executable_lookup or _which_ollama

    @property
    def client(self) -> httpx.Client:
        return self._client

    @property
    def base_url(self) -> str:
        return self._base_url

    @property
    def vision_model_id(self) -> str:
        return self._vision_model_id

    @property
    def text_model_id(self) -> str:
        return self._text_model_id

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def list_models(self, *, timeout_seconds: int | None = None) -> list[str]:
        response = self._client.get(
            "/api/tags", timeout=timeout_seconds or self._connection_timeout_seconds
        )
        response.raise_for_status()
        payload = response.json()
        names: list[str] = []
        for entry in payload.get("models", []):
            name = str(entry.get("name") or entry.get("model") or "").strip()
            if name:
                names.append(name)
        return names

    def model_available(self, model_id: str, models: list[str] | None = None) -> bool:
        if model_id in ("", "CONFIGURE_AFTER_BENCHMARK"):
            return False
        available_models = models if models is not None else self.list_models()
        return any(name == model_id or name.startswith(f"{model_id}:") for name in available_models)

    def model_info(
        self, model_id: str, *, timeout_seconds: int | None = None
    ) -> dict[str, Any] | None:
        if not model_id or model_id == "CONFIGURE_AFTER_BENCHMARK":
            return None
        try:
            response = self._client.post(
                "/api/show",
                json={"name": model_id},
                timeout=timeout_seconds or self._connection_timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
            return payload if isinstance(payload, dict) else None
        except (httpx.HTTPError, ValueError):
            return None

    def capability(self, model_id: str, info: dict[str, Any] | None = None) -> str:
        if self._configured_capability in ("supported", "unsupported"):
            return self._configured_capability
        if info is None:
            info = self.model_info(model_id)
        if not isinstance(info, dict):
            return "unknown"
        capabilities = info.get("capabilities")
        if isinstance(capabilities, list):
            normalised = {str(item).strip().lower() for item in capabilities}
            if "vision" in normalised:
                return "supported"
            if normalised:
                return "unsupported"
        details = info.get("details")
        if isinstance(details, dict):
            detail_capabilities = details.get("capabilities")
            if isinstance(detail_capabilities, list):
                normalised = {str(item).strip().lower() for item in detail_capabilities}
                if "vision" in normalised:
                    return "supported"
                if normalised:
                    return "unsupported"
        return "unknown"

    def check_model(self, model_id: str) -> dict[str, Any]:
        """Return a bounded diagnostic for one model without downloading it."""
        installed = self._executable_lookup() is not None
        if not installed:
            return {
                "status": "not_installed",
                "installed": False,
                "server_reachable": False,
                "model_available": False,
                "vision_capability": "unknown",
                "message": "Ollama executable was not found on PATH.",
            }
        try:
            models = self.list_models()
        except httpx.HTTPError as exc:
            return {
                "status": "not_running",
                "installed": True,
                "server_reachable": False,
                "model_available": False,
                "vision_capability": "unknown",
                "message": f"Ollama server is not reachable: {type(exc).__name__}.",
            }
        available = self.model_available(model_id, models)
        if not available:
            return {
                "status": "model_missing",
                "installed": True,
                "server_reachable": True,
                "model_available": False,
                "vision_capability": "unknown",
                "models": models,
                "message": f"Model '{model_id}' is not available in Ollama.",
            }
        vision_capability = self.capability(model_id)
        if vision_capability == "unsupported":
            return {
                "status": "incompatible",
                "installed": True,
                "server_reachable": True,
                "model_available": True,
                "vision_capability": vision_capability,
                "models": models,
                "message": f"Model '{model_id}' does not advertise vision support.",
            }
        if vision_capability == "unknown":
            return {
                "status": "capability_unknown",
                "installed": True,
                "server_reachable": True,
                "model_available": True,
                "vision_capability": vision_capability,
                "models": models,
                "message": (
                    f"Model '{model_id}' is available, but vision capability could not be verified."
                ),
            }
        return {
            "status": "ready",
            "installed": True,
            "server_reachable": True,
            "model_available": True,
            "vision_capability": vision_capability,
            "models": models,
            "message": f"Model '{model_id}' is available and ready.",
        }

    def probe(self) -> OllamaModelStatus:
        installed = self._executable_lookup() is not None
        if self._vision_model_id in ("", "CONFIGURE_AFTER_BENCHMARK"):
            return OllamaModelStatus(
                status="not_configured",
                base_url=self._base_url,
                model_id=self._vision_model_id,
                server_reachable=False,
                ollama_installed=installed,
                model_available=False,
                vision_capability="unknown",
                text_model_id=self._text_model_id,
                text_model_available=False,
                message="No Ollama vision model is configured.",
                memory=_memory_status(),
            )
        if not installed:
            return OllamaModelStatus(
                status="not_installed",
                base_url=self._base_url,
                model_id=self._vision_model_id,
                server_reachable=False,
                ollama_installed=False,
                model_available=False,
                vision_capability="unknown",
                text_model_id=self._text_model_id,
                text_model_available=False,
                message="Ollama executable was not found on PATH.",
                memory=_memory_status(),
            )
        try:
            models = self.list_models()
        except (httpx.HTTPError, ValueError) as exc:
            return OllamaModelStatus(
                status="not_running",
                base_url=self._base_url,
                model_id=self._vision_model_id,
                server_reachable=False,
                ollama_installed=True,
                model_available=False,
                vision_capability="unknown",
                text_model_id=self._text_model_id,
                text_model_available=False,
                message=f"Ollama server is not reachable: {type(exc).__name__}.",
                memory=_memory_status(),
            )
        vision_available = self.model_available(self._vision_model_id, models)
        text_available = self.model_available(self._text_model_id, models)
        if not vision_available:
            return OllamaModelStatus(
                status="model_missing",
                base_url=self._base_url,
                model_id=self._vision_model_id,
                server_reachable=True,
                ollama_installed=True,
                model_available=False,
                vision_capability="unknown",
                text_model_id=self._text_model_id,
                text_model_available=text_available,
                models=models,
                message=f"Model '{self._vision_model_id}' is not available in Ollama.",
                memory=_memory_status(),
            )
        vision_capability = self.capability(self._vision_model_id)
        if vision_capability == "unsupported":
            status = "incompatible"
        elif vision_capability == "unknown":
            status = "capability_unknown"
        else:
            status = "ready"
        message = {
            "ready": f"Model '{self._vision_model_id}' is available and ready.",
            "incompatible": f"Model '{self._vision_model_id}' does not advertise vision support.",
            "capability_unknown": (
                f"Model '{self._vision_model_id}' is available, but vision capability "
                "could not be verified."
            ),
        }[status]
        return OllamaModelStatus(
            status=status,
            base_url=self._base_url,
            model_id=self._vision_model_id,
            server_reachable=True,
            ollama_installed=True,
            model_available=True,
            vision_capability=vision_capability,
            text_model_id=self._text_model_id,
            text_model_available=text_available,
            models=models,
            message=message,
            memory=_memory_status(),
        )

    def diagnose(self) -> OllamaModelStatus:
        return self.probe()

    def is_ready(self) -> bool:
        return self.probe().ready


def _normalise_capability(value: str) -> str:
    value = str(value or "unknown").strip().lower()
    if value in ("supported", "true", "yes", "vision"):
        return "supported"
    if value in ("unsupported", "false", "no"):
        return "unsupported"
    return "unknown"


def _which_ollama() -> str | None:
    return shutil.which("ollama")


def _memory_status() -> dict[str, Any] | None:
    try:
        import psutil  # type: ignore[import-untyped]
    except ImportError:
        return None
    try:
        process = psutil.Process()
        memory = psutil.virtual_memory()
        return {
            "process_rss_mb": round(process.memory_info().rss / (1024 * 1024), 1),
            "system_available_mb": round(memory.available / (1024 * 1024), 1),
            "system_total_mb": round(memory.total / (1024 * 1024), 1),
            "system_used_percent": memory.percent,
        }
    except Exception:  # noqa: BLE001
        return None


# Backward/alternate names for callers and tests.
OllamaRuntime = OllamaModelService
OllamaRuntimeDetector = OllamaModelService
OllamaModelManager = OllamaModelService
ModelCapabilityValidator = OllamaModelService
