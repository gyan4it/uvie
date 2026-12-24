"""Production VIRL reliability boundary for VLM inference.

This module wraps the *existing* :class:`~uvie.domain.ports.VisionModelAdapter`
at the narrowest common inference point. It does not create a second inference
engine, model client, cache or retry policy: the underlying adapter performs
the single provider call, and :class:`~uvie.application.virl.VisionInferenceReliabilityLayer`
classifies the response and extracts/validates structured claims.

Design constraints (Phase C1.3):
- Conservative, bounded retries with a strictly classified allowlist.
- Overall deadline checked before every attempt and every backoff; a retry can
  never silently extend execution beyond it.
- Caller-side cancellation only; an in-flight synchronous ``httpx.Client.post``
  cannot be interrupted (documented honestly, never simulated).
- Structured diagnostics without credentials, paths, payloads or raw output.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

import httpx
from pydantic import ValidationError as PydanticValidationError

from uvie.application.virl import (
    InferenceOutcome,
    InferenceResult,
    VisionInferenceReliabilityLayer,
)
from uvie.domain.errors import ERROR_REGISTRY, lookup_error
from uvie.domain.models import MediaAsset, ModelObservation
from uvie.domain.ports import VisionModelAdapter
from uvie.media.validator import MediaValidationError
from uvie.security.path_validator import PathSecurityError

logger = logging.getLogger(__name__)

#: VIRL outcomes eligible for a *bounded* retry. Schema failures, model
#: configuration failures and cancellation are never retried.
RETRYABLE_OUTCOMES: frozenset[InferenceOutcome] = frozenset(
    {
        InferenceOutcome.FAILED_TRANSPORT,
        InferenceOutcome.FAILED_TIMEOUT,
        InferenceOutcome.FAILED_EMPTY_RESPONSE,
    }
)

#: Phase A error codes eligible for retry. An allowlist is deliberate: any
#: unrecognised or permanent code (invalid input, unsupported media, schema
#: failure, configuration, resource exhaustion, cancellation) is never retried.
RETRYABLE_ERROR_CODES: frozenset[str] = frozenset(
    {"ADAPTER_UNAVAILABLE", "MODEL_TIMEOUT", "MODEL_UNAVAILABLE", "RATE_LIMITED"}
)

#: Mapper codes produced by MCP/REST that are not in the Phase A registry.
_EXTERNAL_MAPPER_CODES: frozenset[str] = frozenset({"FILE_NOT_FOUND", "INVALID_ARGUMENT"})

_MAX_ALLOWED_RETRIES = 3


class VIRLInferenceError(RuntimeError):
    """Structured, safe inference failure carrying the original error code.

    Preserves ``code`` and ``retryable`` from the classified failure so REST and
    MCP error mapping stay unchanged, while attaching VIRL diagnostics for
    protected logs. Never includes raw exception text or model output.
    """

    def __init__(
        self,
        code: str,
        outcome: InferenceOutcome,
        diagnostics: InferenceDiagnostics,
        *,
        retryable: bool | None = None,
    ) -> None:
        base = lookup_error(code)
        # Preserve mapper-only codes verbatim (MCP/REST legacy behaviour), and
        # never leak raw exception text or model output into the public message.
        self.code = code if code in _EXTERNAL_MAPPER_CODES else base.code
        self.message = (
            "The supplied input was not found."
            if self.code == "FILE_NOT_FOUND"
            else (
                "The supplied input is invalid."
                if self.code == "INVALID_ARGUMENT"
                else base.message
            )
        )
        self.outcome = outcome
        self.diagnostics = diagnostics
        self.retryable = (
            False
            if self.code in _EXTERNAL_MAPPER_CODES
            else (base.retryable if retryable is None else retryable)
        )
        super().__init__(self.message)


@dataclass(frozen=True)
class ReliabilityPolicy:
    """Conservative bounds for one VLM inference call."""

    max_retries: int = 1
    backoff_base_seconds: float = 0.2
    backoff_max_seconds: float = 1.0
    inference_timeout_seconds: float = 180.0
    overall_deadline_seconds: float = 180.0
    cancellation_check: Callable[[], bool] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        # Hard caps prevent an accidental infinite retry loop or unbounded wait.
        object.__setattr__(
            self, "max_retries", max(0, min(int(self.max_retries), _MAX_ALLOWED_RETRIES))
        )
        object.__setattr__(self, "backoff_base_seconds", max(0.0, float(self.backoff_base_seconds)))
        object.__setattr__(
            self,
            "backoff_max_seconds",
            max(0.0, min(float(self.backoff_max_seconds), 5.0)),
        )
        object.__setattr__(
            self, "inference_timeout_seconds", max(0.001, float(self.inference_timeout_seconds))
        )
        object.__setattr__(
            self, "overall_deadline_seconds", max(0.001, float(self.overall_deadline_seconds))
        )

    def backoff_seconds(self, retry_number: int) -> float:
        """Bounded exponential backoff for retry ``retry_number`` (1-based)."""
        return float(
            min(
                float(self.backoff_base_seconds) * (2 ** max(0, retry_number - 1)),
                float(self.backoff_max_seconds),
            )
        )


@dataclass(frozen=True)
class InferenceDiagnostics:
    """Bounded, safe observability record for one inference call."""

    model_id: str
    outcome: str
    duration_ms: float
    timeout_occurred: bool
    retry_count: int
    attempts: int
    failure_category: str
    recovery_outcome: str
    deadline_exceeded: bool
    cancellation_supported: bool = False
    claim_count: int = 0
    schema_valid: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "outcome": self.outcome,
            "duration_ms": round(self.duration_ms, 1),
            "timeout_occurred": self.timeout_occurred,
            "retry_count": self.retry_count,
            "attempts": self.attempts,
            "failure_category": self.failure_category,
            "recovery_outcome": self.recovery_outcome,
            "deadline_exceeded": self.deadline_exceeded,
            "cancellation_supported": self.cancellation_supported,
            "claim_count": self.claim_count,
            "schema_valid": self.schema_valid,
        }


def classify_exception(exc: Exception) -> tuple[str, InferenceOutcome, dict[str, Any]]:
    """Classify an adapter exception into ``(code, VIRL outcome, process kwargs)``.

    The code is preserved from the original exception when it belongs to the
    approved taxonomy; nothing sensitive is copied from its message.
    """
    code = getattr(exc, "code", None)
    if not isinstance(code, str) or not (code in ERROR_REGISTRY or code in _EXTERNAL_MAPPER_CODES):
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            if status == 408:
                code = "MODEL_TIMEOUT"
            elif status == 429:
                code = "RATE_LIMITED"
            elif status >= 500:
                code = "MODEL_UNAVAILABLE"
            else:
                # Permanent client-side rejection: kept visible as a transport
                # failure but never retried (FAILED_MODEL outcome).
                code = "ADAPTER_UNAVAILABLE"
        elif isinstance(exc, httpx.TimeoutException):
            code = "MODEL_TIMEOUT"
        elif isinstance(exc, httpx.RequestError):
            code = "ADAPTER_UNAVAILABLE"
        elif isinstance(exc, MediaValidationError):
            code = "MEDIA_INVALID"
        elif isinstance(exc, PathSecurityError):
            code = "PATH_NOT_ALLOWED"
        elif isinstance(exc, FileNotFoundError):
            code = "FILE_NOT_FOUND"
        elif isinstance(exc, PydanticValidationError):
            code = "OUTPUT_SCHEMA_INVALID"
        elif isinstance(exc, ValueError):
            code = "INVALID_ARGUMENT"
        elif isinstance(exc, NotImplementedError):
            code = "TASK_UNSUPPORTED"
        else:
            code = "INTERNAL_ERROR"

    if code == "MODEL_TIMEOUT":
        return code, InferenceOutcome.FAILED_TIMEOUT, {"timed_out": True}
    if code in ("ADAPTER_UNAVAILABLE", "MODEL_UNAVAILABLE", "RATE_LIMITED"):
        outcome = (
            InferenceOutcome.FAILED_MODEL
            if isinstance(exc, httpx.HTTPStatusError)
            and exc.response.status_code < 500
            and exc.response.status_code not in (408, 429)
            else InferenceOutcome.FAILED_TRANSPORT
        )
        return code, outcome, {"transport_error": code}
    if code == "CANCELLED":
        return code, InferenceOutcome.CANCELLED, {"model_error": code}
    if code in (
        "MODEL_NOT_CONFIGURED",
        "TASK_UNSUPPORTED",
        "MODEL_OUT_OF_MEMORY",
        "RESOURCE_LIMIT",
        "INTERNAL_ERROR",
    ):
        return code, InferenceOutcome.FAILED_MODEL, {"model_error": code}
    return code, InferenceOutcome.FAILED_SCHEMA, {"model_error": code}


def _is_retryable(code: str, outcome: InferenceOutcome) -> bool:
    return code in RETRYABLE_ERROR_CODES and outcome in RETRYABLE_OUTCOMES


def _structured_response_error(raw_response: str | None) -> str | None:
    """Validate JSON-looking model output before ClaimExtractor sees it.

    VIRL's ClaimExtractor intentionally tolerates free text and coerces bad
    claim fields into strings, so a malformed structured payload could otherwise
    be reported as a successful observation. This boundary check fails closed on
    malformed/structurally invalid JSON while leaving ordinary prose untouched.
    """
    if raw_response is None:
        return None
    text = raw_response.strip()
    if not (
        (text.startswith("{") and text.endswith("}"))
        or (text.startswith("[") and text.endswith("]"))
    ):
        return None
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return "malformed_json"
    if not isinstance(parsed, dict):
        return "non_object_json"
    if "claims" not in parsed and "summary" not in parsed:
        return "missing_claims_and_summary"
    if "summary" in parsed and not isinstance(parsed["summary"], str):
        return "invalid_summary_type"
    if "claims" in parsed:
        claims = parsed["claims"]
        if not isinstance(claims, list):
            return "invalid_claims_type"
        for claim in claims:
            if not isinstance(claim, dict):
                return "invalid_claim_type"
            statement = claim.get("statement")
            if not isinstance(statement, str) or not statement.strip() or len(statement) > 2000:
                return "invalid_claim_statement"
    return None


class ReliableVisionAdapter(VisionModelAdapter):
    """Single-adapter VIRL reliability wrapper.

    Delegates every provider operation to ``adapter``; wraps only
    ``analyze_image`` with VIRL classification, ClaimExtractor validation,
    conservative bounded retries and an overall deadline. Reusable and safe
    across sequential requests: it keeps no per-request mutable state.
    """

    def __init__(
        self,
        adapter: VisionModelAdapter,
        virl: VisionInferenceReliabilityLayer | None = None,
        policy: ReliabilityPolicy | None = None,
        on_diagnostics: Callable[[InferenceDiagnostics], None] | None = None,
    ) -> None:
        self._adapter = adapter
        self._policy = policy or ReliabilityPolicy()
        self._virl = virl or VisionInferenceReliabilityLayer(
            model_id=str(adapter.capabilities().get("model_id") or ""),
            timeout_seconds=self._policy.inference_timeout_seconds,
        )
        self._on_diagnostics = on_diagnostics

    @property
    def adapter(self) -> VisionModelAdapter:
        return self._adapter

    @property
    def virl(self) -> VisionInferenceReliabilityLayer:
        return self._virl

    @property
    def policy(self) -> ReliabilityPolicy:
        return self._policy

    @property
    def model_id(self) -> str:
        return str(getattr(self._virl, "_model_id", ""))

    def capabilities(self) -> dict[str, Any]:
        return self._adapter.capabilities()

    def cache_identity(self) -> dict[str, Any] | None:
        identity = getattr(self._adapter, "cache_identity", None)
        if callable(identity):
            result = identity()
            if isinstance(result, dict):
                return result
        return None

    def health_check(self) -> dict[str, Any]:
        return self._adapter.health_check()

    def analyze_video(
        self, asset: MediaAsset, question: str, options: dict[str, Any]
    ) -> ModelObservation:
        # No retry/VIRL wrapper for video: the configured provider does not
        # support it, and this keeps the boundary narrow to actual VLM calls.
        return self._adapter.analyze_video(asset, question, options)

    def close(self) -> None:
        self._adapter.close()

    def analyze_image(
        self,
        asset: MediaAsset,
        question: str,
        options: dict[str, Any],
    ) -> ModelObservation:
        request = self._virl.build_request(self._asset_for_request(asset), question, options)
        deadline = time.monotonic() + self._policy.overall_deadline_seconds
        started = time.perf_counter()
        attempts = 0
        retries = 0
        timeout_occurred = False
        last_outcome = InferenceOutcome.FAILED_TIMEOUT
        last_code = "MODEL_TIMEOUT"
        last_result: InferenceResult | None = None
        last_exc: Exception | None = None
        last_retryable: bool | None = None

        while attempts <= self._policy.max_retries:
            try:
                self._check_cancellation(started, attempts, retries, deadline)
            except asyncio.CancelledError:
                raise

            now = time.monotonic()
            if now >= deadline:
                timeout_occurred = True
                last_code = "MODEL_TIMEOUT"
                last_outcome = InferenceOutcome.FAILED_TIMEOUT
                last_exc = VIRLInferenceError(
                    last_code,
                    last_outcome,
                    self._diagnostics(
                        outcome=last_outcome,
                        duration_ms=(time.perf_counter() - started) * 1000,
                        timeout_occurred=True,
                        retries=retries,
                        attempts=attempts,
                        failure_category=last_code,
                        recovery_outcome="deadline_exceeded",
                        deadline_exceeded=True,
                        result=last_result,
                    ),
                )
                break

            backoff = self._policy.backoff_seconds(retries) if attempts > 0 else 0.0
            if attempts > 0 and now + backoff >= deadline:
                # A retry would extend beyond the overall deadline: keep the
                # original failure classification and stop immediately.
                diag = self._diagnostics(
                    outcome=last_outcome,
                    duration_ms=(time.perf_counter() - started) * 1000,
                    timeout_occurred=True,
                    retries=retries,
                    attempts=attempts,
                    failure_category=last_code,
                    recovery_outcome="deadline_exceeded",
                    deadline_exceeded=True,
                    result=last_result,
                )
                self._emit(diag)
                last_exc = VIRLInferenceError(
                    last_code, last_outcome, diag, retryable=last_retryable
                )
                break
            if backoff > 0:
                time.sleep(backoff)

            attempts += 1
            attempt_started = time.perf_counter()
            try:
                observation = self._adapter.analyze_image(asset, question, options)
            except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
                diag = self._diagnostics(
                    outcome=InferenceOutcome.CANCELLED,
                    duration_ms=(time.perf_counter() - started) * 1000,
                    timeout_occurred=False,
                    retries=retries,
                    attempts=attempts,
                    failure_category="CANCELLED",
                    recovery_outcome="cancelled",
                    deadline_exceeded=False,
                )
                self._emit(diag)
                raise
            except Exception as exc:
                total_ms = (time.perf_counter() - started) * 1000
                attempt_ms = (time.perf_counter() - attempt_started) * 1000
                code, outcome, virl_kwargs = classify_exception(exc)
                result = self._virl.process_response(request, None, attempt_ms, **virl_kwargs)
                if outcome == InferenceOutcome.FAILED_SCHEMA:
                    result.outcome = InferenceOutcome.FAILED_SCHEMA
                    result.schema_valid = False
                    result.limitations.append("VLM inference failed before a valid response")
                timeout_occurred = timeout_occurred or (outcome == InferenceOutcome.FAILED_TIMEOUT)
                last_code = code
                last_outcome = outcome
                last_result = result
                last_exc = exc
                last_retryable = getattr(exc, "retryable", None)
                deadline_hit = time.monotonic() >= deadline

                if (
                    not deadline_hit
                    and _is_retryable(code, outcome)
                    and attempts <= self._policy.max_retries
                ):
                    retries += 1
                    self._emit(
                        self._diagnostics(
                            outcome=outcome,
                            duration_ms=total_ms,
                            timeout_occurred=(outcome == InferenceOutcome.FAILED_TIMEOUT),
                            retries=retries - 1,
                            attempts=attempts,
                            failure_category=code,
                            recovery_outcome="retry_scheduled",
                            deadline_exceeded=False,
                            result=result,
                        )
                    )
                    continue

                self._raise_failure(
                    code=code,
                    outcome=outcome,
                    retries=retries,
                    attempts=attempts,
                    duration_ms=total_ms,
                    timeout_occurred=timeout_occurred,
                    failure_category=code,
                    deadline_exceeded=deadline_hit,
                    result=result,
                    original_exc=exc,
                )

            total_ms = (time.perf_counter() - started) * 1000
            attempt_ms = (time.perf_counter() - attempt_started) * 1000
            schema_error = _structured_response_error(observation.summary)
            if schema_error is not None:
                result = self._virl.process_response(request, observation.summary, attempt_ms)
                result.outcome = InferenceOutcome.FAILED_SCHEMA
                result.schema_valid = False
                result.claims = []
                result.summary = ""
                result.limitations.append("Response failed structured schema validation")
            else:
                result = self._virl.process_response(request, observation.summary, attempt_ms)
            last_result = result
            last_outcome = result.outcome
            last_code = "OUTPUT_SCHEMA_INVALID"

            if result.outcome in (
                InferenceOutcome.FAILED_EMPTY_RESPONSE,
                InferenceOutcome.FAILED_SCHEMA,
            ):
                # An empty/incomplete response may be a transient provider
                # glitch, so a bounded retry is permitted; a schema-invalid
                # response is a permanent failure and is never retried.
                deadline_hit = time.monotonic() >= deadline
                if (
                    not deadline_hit
                    and result.outcome == InferenceOutcome.FAILED_EMPTY_RESPONSE
                    and attempts <= self._policy.max_retries
                ):
                    retries += 1
                    self._emit(
                        self._diagnostics(
                            outcome=result.outcome,
                            duration_ms=total_ms,
                            timeout_occurred=False,
                            retries=retries - 1,
                            attempts=attempts,
                            failure_category=last_code,
                            recovery_outcome="retry_scheduled",
                            deadline_exceeded=False,
                            result=result,
                        )
                    )
                    continue
                self._raise_failure(
                    code=last_code,
                    outcome=result.outcome,
                    retries=retries,
                    attempts=attempts,
                    duration_ms=total_ms,
                    timeout_occurred=False,
                    failure_category=last_code,
                    deadline_exceeded=deadline_hit,
                    result=result,
                    original_exc=None,
                )

            # Successful inference: preserve the original observation contract.
            # VIRL claims and claim validation are diagnostics only; they are
            # never promoted into trusted evidence or public response keys.
            recovery = "recovered_after_retry" if retries > 0 else "first_attempt_success"
            self._emit(
                self._diagnostics(
                    outcome=result.outcome,
                    duration_ms=total_ms,
                    timeout_occurred=timeout_occurred,
                    retries=retries,
                    attempts=attempts,
                    failure_category="NONE",
                    recovery_outcome=recovery,
                    deadline_exceeded=False,
                    result=result,
                )
            )
            return observation

        if last_exc is None:
            last_exc = VIRLInferenceError(
                last_code,
                last_outcome,
                self._diagnostics(
                    outcome=last_outcome,
                    duration_ms=(time.perf_counter() - started) * 1000,
                    timeout_occurred=True,
                    retries=retries,
                    attempts=attempts,
                    failure_category=last_code,
                    recovery_outcome="deadline_exceeded",
                    deadline_exceeded=True,
                    result=last_result,
                ),
            )
        raise last_exc

    @staticmethod
    def _asset_for_request(asset: MediaAsset) -> MediaAsset:
        """Populate a streaming sha256 so VIRL never reads whole files at once.

        The original ``asset`` passed to the provider adapter is untouched; only
        the VIRL provenance request uses the bounded-memory digest copy.
        """
        if asset.sha256 or not asset.storage_ref:
            return asset
        digest = hashlib.sha256()
        try:
            with open(asset.storage_ref, "rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError:
            return asset
        return replace(asset, sha256=digest.hexdigest())

    def _check_cancellation(
        self, started: float, attempts: int, retries: int, deadline: float
    ) -> None:
        check = self._policy.cancellation_check
        if check is not None and check():
            self._emit(
                self._diagnostics(
                    outcome=InferenceOutcome.CANCELLED,
                    duration_ms=(time.perf_counter() - started) * 1000,
                    timeout_occurred=False,
                    retries=retries,
                    attempts=attempts,
                    failure_category="CANCELLED",
                    recovery_outcome="cancelled",
                    deadline_exceeded=time.monotonic() >= deadline,
                )
            )
            raise asyncio.CancelledError("Inference cancelled before attempt")

    def _diagnostics(
        self,
        *,
        outcome: InferenceOutcome,
        duration_ms: float,
        timeout_occurred: bool,
        retries: int,
        attempts: int,
        failure_category: str,
        recovery_outcome: str,
        deadline_exceeded: bool,
        result: InferenceResult | None = None,
    ) -> InferenceDiagnostics:
        return InferenceDiagnostics(
            model_id=self.model_id,
            outcome=outcome.value,
            duration_ms=duration_ms,
            timeout_occurred=timeout_occurred,
            retry_count=retries,
            attempts=attempts,
            failure_category=failure_category,
            recovery_outcome=recovery_outcome,
            deadline_exceeded=deadline_exceeded,
            cancellation_supported=False,
            claim_count=len(result.claims) if result else 0,
            schema_valid=result.schema_valid if result else False,
        )

    def _emit(self, diagnostics: InferenceDiagnostics) -> None:
        """Emit bounded, safe structured diagnostics; never log payloads or paths."""
        logger.info("uvie.virl_inference %s", diagnostics.to_dict())
        if self._on_diagnostics is not None:
            try:
                self._on_diagnostics(diagnostics)
            except Exception:  # noqa: BLE001 - diagnostics must not break inference
                logger.warning("uvie.virl_diagnostics_callback_failed")

    def _raise_failure(
        self,
        *,
        code: str,
        outcome: InferenceOutcome,
        retries: int,
        attempts: int,
        duration_ms: float,
        timeout_occurred: bool,
        failure_category: str,
        deadline_exceeded: bool,
        result: InferenceResult | None,
        original_exc: Exception | None,
    ) -> None:
        if deadline_exceeded:
            recovery = "deadline_exceeded"
        elif retries > 0:
            recovery = "exhausted_retries"
        elif outcome == InferenceOutcome.FAILED_TIMEOUT:
            recovery = "timeout"
        else:
            recovery = "permanent_failure"
        diag = self._diagnostics(
            outcome=outcome,
            duration_ms=duration_ms,
            timeout_occurred=timeout_occurred,
            retries=retries,
            attempts=attempts,
            failure_category=failure_category,
            recovery_outcome=recovery,
            deadline_exceeded=deadline_exceeded,
            result=result,
        )
        self._emit(diag)
        error = VIRLInferenceError(
            code,
            outcome,
            diag,
            retryable=getattr(original_exc, "retryable", None) if original_exc else None,
        )
        if original_exc is not None:
            raise error from original_exc
        raise error
