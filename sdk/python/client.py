"""UVIE Python SDK client.

A thin facade over UVIE that works in two modes:

* ``in-process``: call the application services directly (no HTTP, no
  network). Pass ``services`` and ``allowed_roots``.
* ``HTTP``: call a running UVIE REST API via httpx. Pass ``base_url``.

The client is model-agnostic: it never downloads or loads model weights; it
only forwards requests to configured services/adapters.
"""

from __future__ import annotations

import os
from typing import Any, cast

import httpx

from uvie.domain.models import AnalysisRequest, MediaAsset, Task
from uvie.security.path_validator import resolve_allowed_path

__all__ = ["UvieClient", "UvieClientError"]


class UvieClientError(RuntimeError):
    """Raised when the SDK client cannot complete a request."""


class UvieClient:
    """UVIE client facade over in-process services or a REST API."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        services: dict[str, Any] | None = None,
        allowed_roots: list[str] | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if base_url is not None and services is not None:
            raise UvieClientError(
                "Specify either base_url (HTTP mode) or services (in-process mode), not both."
            )
        if base_url is None and services is None:
            raise UvieClientError("Specify base_url (HTTP mode) or services (in-process mode).")

        self._base_url = base_url.rstrip("/") if base_url else None
        self._services = services or {}
        self._allowed_roots = list(allowed_roots or [])
        self._client = (
            httpx.Client(base_url=self._base_url, timeout=timeout_seconds)
            if self._base_url
            else None
        )

    def _resolve_asset(self, source: str) -> MediaAsset:
        if self._base_url:
            # HTTP mode: the server validates the path. Pass source through.
            return MediaAsset(source_name=os.path.basename(source), storage_ref=source)
        roots = self._allowed_roots
        resolved = resolve_allowed_path(source, roots)
        return MediaAsset(source_name=resolved.name, storage_ref=str(resolved))

    def _request(
        self, method: str, path: str, json: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if self._client is None:
            raise UvieClientError("HTTP mode not configured; use in-process services.")
        try:
            response = self._client.request(method, path, json=json)
            response.raise_for_status()
            return cast(dict[str, Any], response.json())
        except httpx.HTTPStatusError as exc:
            raise UvieClientError(
                f"API request failed: {exc.response.status_code} {exc.response.text}"
            ) from exc
        except httpx.RequestError as exc:
            raise UvieClientError(f"API request failed: {exc}") from exc

    def close(self) -> None:
        if self._client is not None:
            self._client.close()

    def __enter__(self) -> UvieClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    # ---- operations ----

    def health(self) -> dict[str, Any]:
        if self._client is not None:
            return self._request("GET", "/v1/health")
        return {"status": "healthy", "service": "uvie"}

    def analyze_image(
        self,
        source: str,
        question: str | None = None,
        detail: str = "normal",
        include_colors: bool = False,
    ) -> dict[str, Any]:
        if self._client is not None:
            return self._request(
                "POST",
                "/v1/analyze/image",
                json={
                    "source": source,
                    "question": question,
                    "detail": detail,
                    "include_colors": include_colors,
                },
            )
        image_service = self._services.get("image_service")
        if image_service is None:
            raise UvieClientError("image_service not configured for in-process mode.")
        asset = self._resolve_asset(source)
        domain_request = AnalysisRequest(
            task=Task.IMAGE_ANALYZE,
            question=question,
            options={"detail": detail, "include_colors": include_colors},
        )
        result = image_service.analyze(domain_request, asset)
        return {
            "status": "completed",
            "result": {
                "request_id": str(result.request_id),
                "api_version": result.api_version,
                "task": str(result.task),
                "summary": result.summary,
                "findings": [
                    {
                        "category": f.category,
                        "label": f.label,
                        "description": f.description,
                        "source_type": str(f.source_type),
                        "confidence": f.confidence,
                    }
                    for f in result.findings
                ],
                "measurements": result.measurements,
                "limitations": result.limitations,
                "model": (
                    {
                        "adapter": result.model.adapter,
                        "model_id": result.model.model_id,
                        "runtime": result.model.runtime,
                    }
                    if result.model
                    else None
                ),
                "timing_ms": result.timing_ms,
            },
        }

    def extract_colors(self, source: str, palette_size: int = 8) -> dict[str, Any]:
        if self._client is not None:
            return self._request(
                "POST",
                "/v1/analyze/colors",
                json={"source": source, "palette_size": palette_size},
            )
        color_service = self._services.get("color_service")
        if color_service is None:
            raise UvieClientError("color_service not configured for in-process mode.")
        asset = self._resolve_asset(source)
        result = color_service.analyze_colors(asset, palette_size)
        return {"status": "completed", "result": result}

    def read_document(self, source: str) -> dict[str, Any]:
        if self._client is not None:
            return self._request("POST", "/v1/analyze/document", json={"source": source})
        document_service = self._services.get("document_service")
        if document_service is None:
            raise UvieClientError("document_service not configured for in-process mode.")
        asset = self._resolve_asset(source)
        result = document_service.read_document(asset)
        return {"status": "completed", "result": result}

    def analyze_layout(self, source: str) -> dict[str, Any]:
        if self._client is not None:
            return self._request("POST", "/v1/analyze/layout", json={"source": source})
        layout_service = self._services.get("layout_service")
        if layout_service is None:
            raise UvieClientError("layout_service not configured for in-process mode.")
        asset = self._resolve_asset(source)
        result = layout_service.analyze_layout(asset)
        return {"status": "completed", "result": result}

    def analyze_video(self, source: str, max_frames: int = 12, fps: float = 1.0) -> dict[str, Any]:
        if self._client is not None:
            return self._request(
                "POST",
                "/v1/analyze/video",
                json={"source": source, "max_frames": max_frames, "fps": fps},
            )
        video_service = self._services.get("video_service")
        if video_service is None:
            raise UvieClientError("video_service not configured for in-process mode.")
        asset = self._resolve_asset(source)
        return cast(
            dict[str, Any],
            video_service.analyze_video(asset, max_frames=max_frames, fps=fps),
        )
