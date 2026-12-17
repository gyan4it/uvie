"""Vision Inference Reliability Layer (VIRL).

Sits between the Ollama VLM adapter and EvidenceFusion. Every inference
attempt ends in a valid, traceable structured result or an explicit,
diagnosable failure. Empty/None/malformed responses are never labelled
successful.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from uvie.domain.models import MediaAsset


class InferenceOutcome(StrEnum):
    SUCCESS_WITH_CLAIMS = "SUCCESS_WITH_CLAIMS"
    SUCCESS_NO_CLAIMS = "SUCCESS_NO_CLAIMS"
    PARTIAL = "PARTIAL"
    FAILED_EMPTY_RESPONSE = "FAILED_EMPTY_RESPONSE"
    FAILED_TIMEOUT = "FAILED_TIMEOUT"
    FAILED_TRANSPORT = "FAILED_TRANSPORT"
    FAILED_MODEL = "FAILED_MODEL"
    FAILED_SCHEMA = "FAILED_SCHEMA"
    SKIPPED_BY_POLICY = "SKIPPED_BY_POLICY"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class InferenceRequest:
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    asset_name: str = ""
    asset_sha256: str | None = None
    asset_width: int | None = None
    asset_height: int | None = None
    question: str | None = None
    model_id: str = ""
    model_digest: str | None = None
    prompt_version: str = "v1"
    inference_options: dict[str, Any] = field(default_factory=dict)
    timeout_seconds: float = 180.0
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "asset_name": self.asset_name,
            "asset_sha256": self.asset_sha256,
            "asset_dimensions": [self.asset_width, self.asset_height],
            "question": self.question,
            "model_id": self.model_id,
            "model_digest": self.model_digest,
            "prompt_version": self.prompt_version,
            "inference_options": dict(self.inference_options),
            "timeout_seconds": self.timeout_seconds,
            "started_at": self.started_at.isoformat(),
        }


@dataclass
class InferenceResult:
    request_id: str = ""
    outcome: InferenceOutcome = InferenceOutcome.FAILED_EMPTY_RESPONSE
    raw_response: str = ""
    response_length: int = 0
    response_present: bool = False
    schema_valid: bool = False
    claims: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    limitations: list[str] = field(default_factory=list)
    model_id: str = ""
    model_digest: str | None = None
    prompt_version: str = "v1"
    duration_ms: float = 0.0
    started_at: str = ""
    ended_at: str = ""
    error_class: str | None = None
    error_message: str | None = None
    resource: dict[str, Any] = field(default_factory=dict)

    @property
    def is_success(self) -> bool:
        return self.outcome in (
            InferenceOutcome.SUCCESS_WITH_CLAIMS,
            InferenceOutcome.SUCCESS_NO_CLAIMS,
            InferenceOutcome.PARTIAL,
        )

    @property
    def is_failure(self) -> bool:
        return self.outcome in (
            InferenceOutcome.FAILED_EMPTY_RESPONSE,
            InferenceOutcome.FAILED_TIMEOUT,
            InferenceOutcome.FAILED_TRANSPORT,
            InferenceOutcome.FAILED_MODEL,
            InferenceOutcome.FAILED_SCHEMA,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "outcome": str(self.outcome),
            "raw_response_length": self.response_length,
            "response_present": self.response_present,
            "schema_valid": self.schema_valid,
            "claims": list(self.claims),
            "summary": self.summary,
            "limitations": list(self.limitations),
            "model_id": self.model_id,
            "model_digest": self.model_digest,
            "prompt_version": self.prompt_version,
            "duration_ms": round(self.duration_ms, 1),
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "error_class": self.error_class,
            "error_message": self.error_message,
            "resource": dict(self.resource),
            "is_success": self.is_success,
        }


class ClaimExtractor:
    @staticmethod
    def extract(raw_text: str | None) -> tuple[list[dict[str, Any]], str]:
        if not raw_text or not raw_text.strip():
            return [], ""
        text = raw_text.strip()
        claims: list[dict[str, Any]] = []
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                if "claims" in parsed and isinstance(parsed["claims"], list):
                    for c in parsed["claims"]:
                        if isinstance(c, dict) and c.get("statement"):
                            claims.append(
                                {
                                    "statement": str(c.get("statement", "")),
                                    "category": str(c.get("category", "observation")),
                                    "source": "model",
                                    "status": "model_inferred",
                                }
                            )
                if "summary" in parsed:
                    text = str(parsed["summary"])
                elif claims:
                    text = " | ".join(c["statement"] for c in claims)
        except (json.JSONDecodeError, ValueError):
            pass
        if not claims and text:
            claims.append(
                {
                    "statement": text[:500],
                    "category": "summary",
                    "source": "model",
                    "status": "model_inferred",
                }
            )
        return claims, text

    @staticmethod
    def validate_claim(claim: dict[str, Any]) -> bool:
        if not isinstance(claim, dict):
            return False
        if not claim.get("statement"):
            return False
        if not isinstance(claim.get("statement"), str):
            return False
        if len(claim["statement"]) > 2000:
            return False
        return True

    @staticmethod
    def validate_claims(
        claims: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        valid = []
        rejected = []
        for claim in claims:
            if ClaimExtractor.validate_claim(claim):
                valid.append(claim)
            else:
                rejected.append({"claim": claim, "reason": "schema_validation_failed"})
        return valid, rejected


class VisionInferenceReliabilityLayer:
    def __init__(
        self,
        model_id: str = "qwen2.5vl:3b",
        model_digest: str | None = None,
        prompt_version: str = "v1",
        timeout_seconds: float = 180.0,
    ) -> None:
        self._model_id = model_id
        self._model_digest = model_digest
        self._prompt_version = prompt_version
        self._timeout_seconds = timeout_seconds

    def build_request(
        self,
        asset: MediaAsset,
        question: str | None = None,
        options: dict[str, Any] | None = None,
    ) -> InferenceRequest:
        sha = asset.sha256
        if not sha and asset.storage_ref:
            try:
                with open(asset.storage_ref, "rb") as f:
                    sha = hashlib.sha256(f.read()).hexdigest()
            except Exception:  # noqa: BLE001
                sha = None
        return InferenceRequest(
            asset_name=asset.source_name or "",
            asset_sha256=sha,
            asset_width=asset.width,
            asset_height=asset.height,
            question=question,
            model_id=self._model_id,
            model_digest=self._model_digest,
            prompt_version=self._prompt_version,
            inference_options=dict(options or {}),
            timeout_seconds=self._timeout_seconds,
        )

    def classify_response(
        self,
        raw_response: str | None,
        duration_ms: float,
        timed_out: bool = False,
        transport_error: str | None = None,
        model_error: str | None = None,
        schema_error: str | None = None,
    ) -> InferenceOutcome:
        if transport_error:
            return InferenceOutcome.FAILED_TRANSPORT
        if model_error:
            return InferenceOutcome.FAILED_MODEL
        if timed_out:
            return InferenceOutcome.FAILED_TIMEOUT
        if raw_response is None:
            return InferenceOutcome.FAILED_EMPTY_RESPONSE
        if not raw_response.strip():
            return InferenceOutcome.FAILED_EMPTY_RESPONSE
        if schema_error:
            return InferenceOutcome.FAILED_SCHEMA
        return InferenceOutcome.SUCCESS_NO_CLAIMS

    def process_response(
        self,
        request: InferenceRequest,
        raw_response: str | None,
        duration_ms: float,
        timed_out: bool = False,
        transport_error: str | None = None,
        model_error: str | None = None,
    ) -> InferenceResult:
        ended_at = datetime.now(UTC).isoformat()
        response_present = raw_response is not None and bool(raw_response.strip())
        response_length = len(raw_response) if raw_response else 0

        if transport_error:
            outcome = InferenceOutcome.FAILED_TRANSPORT
        elif model_error:
            outcome = InferenceOutcome.FAILED_MODEL
        elif timed_out:
            outcome = InferenceOutcome.FAILED_TIMEOUT
        elif not response_present:
            outcome = InferenceOutcome.FAILED_EMPTY_RESPONSE
        else:
            claims, summary = ClaimExtractor.extract(raw_response)
            valid_claims, rejected = ClaimExtractor.validate_claims(claims)
            if rejected and not valid_claims:
                outcome = InferenceOutcome.FAILED_SCHEMA
            elif rejected:
                outcome = InferenceOutcome.PARTIAL
            elif valid_claims:
                outcome = InferenceOutcome.SUCCESS_WITH_CLAIMS
            else:
                outcome = InferenceOutcome.SUCCESS_NO_CLAIMS

        claims = []
        summary = ""
        schema_valid = False
        rejected_claims: list[dict[str, Any]] = []
        if response_present:
            claims, summary = ClaimExtractor.extract(raw_response)
            claims, rejected_claims = ClaimExtractor.validate_claims(claims)
            schema_valid = len(rejected_claims) == 0

        limitations = []
        if rejected_claims:
            limitations.append(f"{len(rejected_claims)} claim(s) rejected by schema validation")
        if not response_present:
            limitations.append("No response received from model")

        result = InferenceResult(
            request_id=request.request_id,
            outcome=outcome,
            raw_response=raw_response or "",
            response_length=response_length,
            response_present=response_present,
            schema_valid=schema_valid,
            claims=claims,
            summary=summary,
            limitations=limitations,
            model_id=request.model_id,
            model_digest=request.model_digest,
            prompt_version=request.prompt_version,
            duration_ms=duration_ms,
            started_at=request.started_at.isoformat(),
            ended_at=ended_at,
            error_class=transport_error or model_error,
            error_message=transport_error or model_error,
        )
        return result

    def to_fusion_claims(self, result: InferenceResult) -> list[dict[str, Any]]:
        fusion_claims = []
        for claim in result.claims:
            fusion_claims.append(
                {
                    "statement": claim.get("statement", ""),
                    "source": "model",
                    "status": "model_inferred",
                    "request_id": result.request_id,
                    "model_id": result.model_id,
                }
            )
        return fusion_claims
