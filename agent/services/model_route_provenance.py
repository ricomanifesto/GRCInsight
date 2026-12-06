"""Composable model route provenance models and summary aggregation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any


class ModelRoutePurpose(str, Enum):
    """Purpose category for a model routing observation."""

    ANALYSIS = "analysis"
    REPORT = "report"
    RELEVANCE = "relevance"
    GENERATION = "generation"


class ModelRouteAttemptOutcome(str, Enum):
    """Terminal outcome of a single model route attempt."""

    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass(frozen=True)
class ModelRouteAttemptObservation:
    """One recorded attempt against a requested model route."""

    requested_model: str
    selected_model: str
    actual_model: str | None = None
    provider: str | None = None
    outcome: ModelRouteAttemptOutcome = ModelRouteAttemptOutcome.SUCCEEDED
    error_code: str | None = None
    retryable: bool = False
    purpose: ModelRoutePurpose | None = None

    def __post_init__(self) -> None:
        outcome = (
            self.outcome
            if isinstance(self.outcome, ModelRouteAttemptOutcome)
            else ModelRouteAttemptOutcome(self.outcome)
        )
        object.__setattr__(self, "outcome", outcome)
        if self.purpose is not None and not isinstance(self.purpose, ModelRoutePurpose):
            object.__setattr__(self, "purpose", ModelRoutePurpose(self.purpose))

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "requested_model": self.requested_model,
            "selected_model": self.selected_model,
            "actual_model": self.actual_model,
            "provider": self.provider,
            "outcome": self.outcome.value,
            "error_code": self.error_code,
            "retryable": bool(self.retryable),
        }
        if self.purpose is not None:
            payload["purpose"] = self.purpose.value
        return payload


@dataclass(frozen=True)
class ModelRouteObservation:
    """A completed model route observation."""

    requested_model: str
    selected_model: str
    actual_model: str | None = None
    provider: str | None = None
    purpose: ModelRoutePurpose = ModelRoutePurpose.GENERATION

    def __post_init__(self) -> None:
        if not isinstance(self.purpose, ModelRoutePurpose):
            object.__setattr__(self, "purpose", ModelRoutePurpose(self.purpose))

    @property
    def used_fallback(self) -> bool:
        return self.selected_model != self.requested_model

    def to_attempt(self) -> ModelRouteAttemptObservation:
        return ModelRouteAttemptObservation(
            requested_model=self.requested_model,
            selected_model=self.selected_model,
            actual_model=self.actual_model,
            provider=self.provider,
            outcome=ModelRouteAttemptOutcome.SUCCEEDED,
            error_code=None,
            retryable=False,
            purpose=self.purpose,
        )


def _dedupe(values: Sequence[str | None]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value for value in values if value))


@dataclass(frozen=True)
class ModelRouteProvenance:
    """Aggregated model route provenance conforming to portfolio-primitives v1."""

    requested_models: tuple[str, ...]
    requested_providers: tuple[str, ...]
    selected_models: tuple[str, ...]
    actual_models: tuple[str, ...]
    providers: tuple[str, ...]
    used_fallback: bool
    request_count: int
    attempts: tuple[ModelRouteAttemptObservation, ...]

    @classmethod
    def summarize(
        cls,
        *,
        requested_models: Sequence[str] = (),
        requested_providers: Sequence[str] = (),
        observations: Sequence[ModelRouteObservation] = (),
        attempts: Sequence[ModelRouteAttemptObservation] = (),
    ) -> ModelRouteProvenance:
        recorded_attempts = (
            tuple(attempts)
            if attempts
            else tuple(observation.to_attempt() for observation in observations)
        )
        succeeded = [
            attempt
            for attempt in recorded_attempts
            if attempt.outcome is ModelRouteAttemptOutcome.SUCCEEDED
        ]
        normalized_requested_models = _dedupe(
            list(requested_models)
            if requested_models
            else [attempt.requested_model for attempt in recorded_attempts]
        )
        normalized_requested_providers = _dedupe(list(requested_providers))
        selected_models = _dedupe([attempt.selected_model for attempt in succeeded])
        actual_models = _dedupe([attempt.actual_model for attempt in succeeded])
        providers = _dedupe([attempt.provider for attempt in succeeded])
        used_fallback = any(
            attempt.selected_model != attempt.requested_model
            or (
                bool(normalized_requested_models)
                and attempt.selected_model not in normalized_requested_models
            )
            for attempt in succeeded
        )
        return cls(
            requested_models=normalized_requested_models,
            requested_providers=normalized_requested_providers,
            selected_models=selected_models,
            actual_models=actual_models,
            providers=providers,
            used_fallback=used_fallback,
            request_count=len(succeeded),
            attempts=recorded_attempts,
        )

    def generation_fallback_state(self) -> str:
        """Summarize whether generation stayed on primary route, fell back, or failed."""
        if self.request_count == 0:
            return "failed" if self.attempts else "unattempted"
        return "fallback" if self.used_fallback else "primary"

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested_models": list(self.requested_models),
            "requested_providers": list(self.requested_providers),
            "selected_models": list(self.selected_models),
            "actual_models": list(self.actual_models),
            "providers": list(self.providers),
            "used_fallback": self.used_fallback,
            "request_count": self.request_count,
            "attempts": [attempt.to_dict() for attempt in self.attempts],
        }
