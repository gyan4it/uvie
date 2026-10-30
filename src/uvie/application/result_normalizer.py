"""Result normaliser: maps adapter observations to stable AnalysisResult.

Attaches provenance and limitations; never fabricates coordinates, colours,
timestamps or confidence values the adapter did not provide.
"""

from __future__ import annotations

from uvie.domain.enums import Status
from uvie.domain.models import (
    AnalysisRequest,
    AnalysisResult,
    ModelMetadata,
    ModelObservation,
)
from uvie.domain.ports import ResultNormalizer


class DefaultResultNormalizer(ResultNormalizer):
    """Normalise a provider-neutral observation into an AnalysisResult."""

    def normalize(
        self,
        request: AnalysisRequest,
        observation: ModelObservation,
    ) -> AnalysisResult:
        return AnalysisResult(
            request_id=request.request_id,
            api_version=request.api_version,
            status=Status.COMPLETED,
            task=request.task,
            summary=observation.summary,
            findings=list(observation.findings),
            evidence=list(observation.evidence),
            measurements=dict(observation.measurements),
            limitations=list(observation.limitations),
            model=ModelMetadata(
                adapter=observation.runtime or "",
                model_id=observation.model_id,
                runtime=observation.runtime,
                prompt_version=observation.prompt_version,
                timing_ms=dict(observation.timing_ms or {}),
            ),
            timing_ms=dict(observation.timing_ms or {}),
        )
