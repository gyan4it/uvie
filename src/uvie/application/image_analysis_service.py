"""Image analysis application service.

Orchestrates secure media input, task routing, VLM inference and result
normalisation. Business logic lives here; vendor SDKs stay in adapters.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from uvie.application.cache import CacheManager
from uvie.application.provenance_capture import (
    asset_source_hash,
    bind_diagnostics,
    build_provenance,
    current_diagnostics,
    diagnostics_provenance_fields,
    without_provenance,
)
from uvie.domain.errors import ADAPTER_UNAVAILABLE, MODEL_NOT_CONFIGURED, lookup_error
from uvie.domain.evidence_envelope import ProvenanceRecord
from uvie.domain.models import (
    AnalysisRequest,
    AnalysisResult,
    MediaAsset,
    ModelObservation,
)
from uvie.domain.perception import Provenance
from uvie.domain.ports import (
    ResultNormalizer,
    TaskRouter,
    VisionModelAdapter,
)

#: Bump when the cache payload shape changes so old entries are not reused.
VLM_CACHE_SCHEMA = "uvie.vlm_cache.v1"

#: Version of the default VLM prompt/question contract. Callers that change the
#: prompt wording must pass a different question (captured in the key) or bump
#: this constant so cached responses are never reused across prompts.
VLM_PROMPT_VERSION = "v1"


class AdapterUnavailableError(RuntimeError):
    """Raised when the routed adapter cannot be reached."""

    def __init__(self, adapter: str, reason: str) -> None:
        self.code = lookup_error(ADAPTER_UNAVAILABLE.code).code
        self.message = f"Adapter '{adapter}' is unavailable: {reason}"
        super().__init__(self.message)


class ModelNotConfiguredError(RuntimeError):
    """Raised when no model is configured for the requested task."""

    def __init__(self, task: str) -> None:
        self.code = lookup_error(MODEL_NOT_CONFIGURED.code).code
        self.message = f"No model configured for task '{task}'."
        super().__init__(self.message)


class ImageAnalysisService:
    """Run semantic image analysis through a configured VLM adapter."""

    def __init__(
        self,
        task_router: TaskRouter,
        result_normalizer: ResultNormalizer,
        adapters: dict[str, VisionModelAdapter],
        cache: CacheManager | None = None,
    ) -> None:
        self._task_router = task_router
        self._result_normalizer = result_normalizer
        self._adapters = adapters
        # G-02 (scoped): optional fingerprint cache for VLM observations only.
        # No JobQueue / PDF lifecycle wiring is added here.
        self._cache = cache

    def analyze(
        self,
        request: AnalysisRequest,
        asset: MediaAsset,
        *,
        parent_evidence_ids: Iterable[Any] | None = None,
    ) -> AnalysisResult:
        """Analyse one asset and attach real domain provenance to the result.

        ``parent_evidence_ids`` is additive and optional: when the caller holds
        genuine parent evidence (for example a sampled video frame's source),
        those identities are preserved; otherwise no parent is invented.
        """
        if not self._task_router.supports(str(request.task)):
            raise ModelNotConfiguredError(str(request.task))

        if str(request.task) == "image.layout":
            try:
                from uvie.application.layout_analysis_service import LayoutAnalysisService
                from uvie.domain.enums import SourceType
                from uvie.domain.models import Finding, ModelObservation
                from uvie.intelligence.cv.layout_analyzer import OpenCVLayoutAnalyzer

                analyzer = OpenCVLayoutAnalyzer()
                service = LayoutAnalysisService(analyzer)
                layout_result = service.analyze_layout(asset)
                findings = [
                    Finding(
                        category="layout",
                        label="layout_analysis",
                        description="Deterministic layout analysis",
                        source_type=SourceType.CV,
                        confidence=1.0,
                    )
                ]
                observation = ModelObservation(
                    summary=f"Layout analysis: {layout_result.get('region_count', 0)} regions",
                    findings=findings,
                    measurements=without_provenance(layout_result),
                    limitations=[],
                    model_id="opencv",
                    runtime="local",
                )
                normalized = self._result_normalizer.normalize(request, observation)
                return self._attach_provenance(
                    normalized,
                    self._layout_provenance(layout_result, asset, parent_evidence_ids),
                )
            except Exception:  # noqa: S110 - optional layout path; fall through to adapter
                pass

        adapter_name = self._task_router.route(request)
        adapter = self._adapters.get(adapter_name)
        if adapter is None:
            raise AdapterUnavailableError(adapter_name, "not registered")

        # Real content hash, computed once and shared by the cache key and
        # provenance (never re-read, never invented).
        digest = self._asset_digest(asset)
        identity: Any = self._adapter_identity(adapter) if self._cache is not None else None
        cache_key = self._cache_key(adapter_name, adapter, request, asset, asset_digest=digest)
        if cache_key is not None and self._cache is not None:
            started = time.perf_counter()
            cached = self._cache.get(cache_key)
            if cached is not None:
                cached_observation = self._observation_from_cache(cached)
                if cached_observation is not None:
                    normalized = self._result_normalizer.normalize(request, cached_observation)
                    return self._attach_provenance(
                        normalized,
                        build_provenance(
                            engine="uvie",
                            method="vlm_image_analysis",
                            adapter=adapter_name,
                            model_id=cached_observation.model_id or None,
                            model_digest=self._identity_digest(identity),
                            source_hash=digest,
                            duration_ms=(time.perf_counter() - started) * 1000,
                            parent_evidence_ids=parent_evidence_ids,
                            transformation_history=["observation_loaded_from_vlm_cache"],
                        ),
                    )

        # One inference call only. C1.3 VIRL diagnostics emitted by the reliable
        # adapter during this call are captured in this context; no second call
        # is made for provenance.
        reset_diagnostics = bind_diagnostics()
        started = time.perf_counter()
        try:
            observation = adapter.analyze_image(
                asset, request.question or "", request.options or {}
            )
            wall_ms = (time.perf_counter() - started) * 1000
            diagnostics = current_diagnostics()
        finally:
            reset_diagnostics()

        if cache_key is not None and self._cache is not None:
            payload = self._observation_to_cache(observation)
            if payload is not None:
                try:
                    self._cache.put(cache_key, payload)
                except OSError:
                    pass

        diag_fields = diagnostics_provenance_fields(diagnostics)
        normalized = self._result_normalizer.normalize(request, observation)
        return self._attach_provenance(
            normalized,
            build_provenance(
                engine="uvie",
                method="vlm_image_analysis",
                adapter=adapter_name,
                model_id=observation.model_id or diag_fields.get("model_id"),
                model_digest=self._identity_digest(identity),
                source_hash=digest or asset_source_hash(asset),
                duration_ms=diag_fields.get("duration_ms", wall_ms),
                parent_evidence_ids=parent_evidence_ids,
            ),
        )

    # ---- C1.4 provenance helpers -------------------------------------------

    @staticmethod
    def _attach_provenance(result: AnalysisResult, provenance: Provenance) -> AnalysisResult:
        """Attach provenance only to genuine ``AnalysisResult`` instances.

        A custom ``ResultNormalizer`` may return another object type; its
        contract is preserved unchanged instead of failing in
        ``dataclasses.replace``.
        """
        if isinstance(result, AnalysisResult):
            return dataclasses.replace(result, provenance=provenance)
        return result

    @staticmethod
    def _identity_digest(identity: Any) -> str | None:
        """Real model digest from the adapter's own identity, if it exposed one."""
        if isinstance(identity, dict):
            digest = identity.get("model_digest")
            return str(digest) if digest else None
        return None

    @staticmethod
    def _layout_provenance(
        layout_result: dict[str, Any],
        asset: MediaAsset,
        parent_evidence_ids: Iterable[Any] | None,
    ) -> Provenance:
        """Reuse the layout service's own typed provenance when available."""
        record = layout_result.get("provenance")
        if isinstance(record, dict):
            try:
                prov = cast(
                    Provenance, ProvenanceRecord.model_validate(record).to_domain_provenance()
                )
                return dataclasses.replace(
                    prov,
                    parent_evidence_ids=[
                        *dict.fromkeys(
                            [
                                *prov.parent_evidence_ids,
                                *[str(p) for p in parent_evidence_ids or ()],
                            ]
                        )
                    ],
                )
            except Exception:  # noqa: BLE001, S110 - fall back to direct construction
                pass
        return build_provenance(
            engine="opencv",
            method="layout_analysis",
            model_id="opencv",
            source_hash=asset.sha256,
            parent_evidence_ids=parent_evidence_ids,
        )

    # ---- VLM result cache -------------------------------------------------

    @staticmethod
    def _asset_digest(asset: MediaAsset) -> str | None:
        """Content digest of the submitted input (hash field or file bytes)."""
        if asset.sha256:
            return str(asset.sha256)
        if not asset.storage_ref:
            return None
        path = Path(asset.storage_ref)
        try:
            if not path.is_file():
                return None
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            return digest.hexdigest()
        except OSError:
            return None

    @staticmethod
    def _adapter_identity(adapter: VisionModelAdapter) -> Any:
        """Model identity for the cache key (prefer digest-aware identity)."""
        identity_fn = getattr(adapter, "cache_identity", None)
        if callable(identity_fn):
            try:
                identity = identity_fn()
            except Exception:  # noqa: BLE001 - identity fallback only
                identity = None
            if identity is not None:
                return identity
        try:
            return adapter.capabilities()
        except Exception:  # noqa: BLE001 - identity fallback only
            return {"adapter": type(adapter).__name__}

    def _cache_key(
        self,
        adapter_name: str,
        adapter: VisionModelAdapter,
        request: AnalysisRequest,
        asset: MediaAsset,
        *,
        asset_digest: str | None = None,
    ) -> str | None:
        """Fingerprint every input that can change the VLM answer.

        Includes schema/prompt version, adapter/model identity (digest when the
        adapter exposes one), task, exact question, options, input content hash,
        dimensions and media type. Returns ``None`` when no stable input hash is
        available, so the cache is skipped rather than risking a wrong hit.
        """
        if self._cache is None:
            return None
        digest = asset_digest if asset_digest is not None else self._asset_digest(asset)
        if digest is None:
            return None
        payload = {
            "schema": VLM_CACHE_SCHEMA,
            "prompt_version": VLM_PROMPT_VERSION,
            "adapter": adapter_name,
            "model": self._adapter_identity(adapter),
            "task": str(request.task),
            "question": request.question or "",
            "options": request.options or {},
            "asset_sha256": digest,
            "width": asset.width,
            "height": asset.height,
            "media_type": str(asset.media_type),
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
        return self._cache.fingerprint(canonical)

    @staticmethod
    def _observation_to_cache(observation: ModelObservation) -> dict[str, Any] | None:
        """Serialise a cacheable observation; skip structured findings/evidence."""
        if observation.findings or observation.evidence:
            return None
        return {
            "summary": observation.summary,
            "measurements": observation.measurements,
            "limitations": list(observation.limitations),
            "model_id": observation.model_id,
            "runtime": observation.runtime,
            "prompt_version": observation.prompt_version,
            "timing_ms": dict(observation.timing_ms or {}),
        }

    @staticmethod
    def _observation_from_cache(payload: Any) -> ModelObservation | None:
        if not isinstance(payload, dict):
            return None
        if not isinstance(payload.get("summary"), str):
            return None
        measurements = payload.get("measurements")
        limitations = payload.get("limitations")
        timing = payload.get("timing_ms")
        if not isinstance(measurements, dict) or not isinstance(limitations, list):
            return None
        if not isinstance(timing, dict):
            return None
        try:
            timing_ms = {str(key): int(value) for key, value in timing.items()}
        except (TypeError, ValueError):
            timing_ms = {}
        prompt_version = payload.get("prompt_version")
        return ModelObservation(
            summary=payload["summary"],
            measurements=dict(measurements),
            limitations=[str(item) for item in limitations],
            model_id=str(payload.get("model_id") or ""),
            runtime=str(payload.get("runtime") or ""),
            prompt_version=str(prompt_version) if prompt_version else None,
            timing_ms=timing_ms,
        )
