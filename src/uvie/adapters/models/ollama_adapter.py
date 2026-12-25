"""Ollama VLM adapter.

Implements :class:`uvie.domain.ports.VisionModelAdapter` against a local
Ollama instance. No model weights are downloaded here; the model must be
configured and pulled separately after licence review.
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import httpx

from uvie.domain.errors import (
    ADAPTER_UNAVAILABLE,
    MODEL_NOT_CONFIGURED,
    MODEL_TIMEOUT,
    lookup_error,
)
from uvie.domain.models import MediaAsset, ModelObservation
from uvie.domain.ports import VisionModelAdapter


class OllamaAdapter(VisionModelAdapter):
    """Ollama-backed vision-language model adapter."""

    def __init__(
        self,
        base_url: str,
        model_id: str,
        timeout_seconds: int = 180,
        max_input_dimension: int = 1024,
        connection_timeout_seconds: int = 10,
        client: httpx.Client | None = None,
        request_options: dict[str, Any] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model_id = model_id
        self._timeout = httpx.Timeout(timeout_seconds, connect=connection_timeout_seconds)
        self._owns_client = client is None
        self._client = client or httpx.Client(base_url=self._base_url, timeout=self._timeout)
        self._max_input_dimension = max_input_dimension
        self._request_options = dict(request_options or {})
        self._digest_checked = False
        self._model_digest_cache: str | None = None

    def capabilities(self) -> dict[str, Any]:
        return {
            "adapter": "ollama",
            "model_id": self._model_id,
            "tasks": ["image.analyze", "visual_question"],
            "modalities": ["image"],
        }

    def cache_identity(self) -> dict[str, Any]:
        """Identity used in VLM result cache keys (includes model digest).

        The digest is fetched lazily once from ``/api/tags`` and kept on the
        adapter. If Ollama is unreachable it is ``None``; the identity still
        includes the configured model id, so cache entries never cross models.
        """
        return {
            "adapter": "ollama",
            "model_id": self._model_id,
            "model_digest": self._model_digest(),
        }

    def _model_digest(self) -> str | None:
        if self._digest_checked:
            return self._model_digest_cache
        self._digest_checked = True
        try:
            response = self._client.get("/api/tags", timeout=5.0)
            response.raise_for_status()
            for entry in response.json().get("models", []):
                name = str(entry.get("name") or entry.get("model") or "")
                if name == self._model_id or name.startswith(f"{self._model_id}:"):
                    digest = entry.get("digest")
                    if digest:
                        self._model_digest_cache = str(digest)
                    break
        except Exception:  # noqa: BLE001, S110 - identity fallback only
            pass
        return self._model_digest_cache

    def health_check(self) -> dict[str, Any]:
        try:
            response = self._client.get("/api/tags", timeout=10.0)
            response.raise_for_status()
            models = response.json().get("models", [])
            available = any(m.get("name", "").startswith(self._model_id) for m in models)
            return {
                "status": "healthy" if available else "degraded",
                "adapter": "ollama",
                "model_id": self._model_id,
                "model_available": available,
            }
        except httpx.RequestError as exc:
            return {
                "status": "unhealthy",
                "adapter": "ollama",
                "model_id": self._model_id,
                "error": str(exc),
            }

    def analyze_image(
        self,
        asset: MediaAsset,
        question: str,
        options: dict[str, Any],
    ) -> ModelObservation:
        if not self._model_id or self._model_id == "CONFIGURE_AFTER_BENCHMARK":
            raise ModelNotConfiguredError(str(asset.source_name or "image"))

        image_b64 = self._encode_image(asset)
        payload = {
            "model": self._model_id,
            "prompt": question or "Describe the image.",
            "images": [image_b64],
            "stream": False,
        }
        # Optional model-specific parameters are additive and never replace the
        # core request fields unless explicitly provided by configuration.
        payload.update(self._request_options)

        try:
            response = self._client.post("/api/generate", json=payload)
            response.raise_for_status()
            data = response.json()
        except httpx.TimeoutException as exc:
            raise ModelTimeoutError(str(exc)) from exc
        except httpx.RequestError as exc:
            raise AdapterUnavailableError("ollama", str(exc)) from exc

        return ModelObservation(
            summary=data.get("response", ""),
            model_id=self._model_id,
            runtime="ollama",
            timing_ms={"total": int(data.get("total_duration", 0)) // 1_000_000},
        )

    def analyze_video(
        self,
        asset: MediaAsset,
        question: str,
        options: dict[str, Any],
    ) -> ModelObservation:
        raise NotImplementedError("Video analysis not supported by Ollama adapter yet.")

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _encode_image(self, asset: MediaAsset) -> str:
        path = Path(asset.storage_ref or asset.source_name)
        # Adaptive resolution: downscale large images to avoid VLM timeouts.
        try:
            from PIL import Image

            with Image.open(path) as opened:
                img: Image.Image = opened
                w, h = img.size
                scale = min(self._max_input_dimension / max(w, h), 1.0)
                if scale < 1.0:
                    new_w = max(1, int(w * scale))
                    new_h = max(1, int(h * scale))
                    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                    import io

                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    return base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:  # noqa: BLE001, S110 - fall back to raw bytes
            pass
        with path.open("rb") as handle:
            return base64.b64encode(handle.read()).decode("ascii")


class AdapterUnavailableError(RuntimeError):
    def __init__(self, adapter: str, reason: str) -> None:
        self.code = lookup_error(ADAPTER_UNAVAILABLE.code).code
        self.message = f"Adapter '{adapter}' is unavailable: {reason}"
        super().__init__(self.message)


class ModelTimeoutError(RuntimeError):
    def __init__(self, reason: str) -> None:
        self.code = lookup_error(MODEL_TIMEOUT.code).code
        self.message = f"Model request timed out: {reason}"
        super().__init__(self.message)


class ModelNotConfiguredError(RuntimeError):
    def __init__(self, source: str) -> None:
        self.code = lookup_error(MODEL_NOT_CONFIGURED.code).code
        self.message = f"No model configured for source '{source}'."
        super().__init__(self.message)
