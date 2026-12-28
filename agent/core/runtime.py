"""Invocation-scoped runtime limits shared across service entry paths."""

from contextvars import ContextVar, Token
from collections.abc import Callable
from datetime import timezone
from email.utils import parsedate_to_datetime
import math
import re
import time

CALLER_DEADLINE_HEADER = "x-grc-caller-deadline-unix-ms"
CALLER_COMPLETION_RESERVE_SECONDS = 30.0

_model_deadline: ContextVar[float | None] = ContextVar("model_deadline", default=None)
_report_id: ContextVar[str | None] = ContextVar("report_id", default=None)
# Report handles issued by the direct runner (report-<run_id>-<attempt>) or timestamped format.
REPORT_ID_PATTERN = re.compile(r"(?:report_[0-9]{8}_[0-9]{6}_[0-9]{3}|report-[0-9]+-[0-9]+)")


def deadline_from_unix_ms(
    value: str | int | float | None,
    *,
    monotonic_clock: Callable[[], float] = time.monotonic,
    wall_clock: Callable[[], float] = time.time,
) -> float | None:
    """Convert a cross-process caller deadline into a local model deadline."""
    if value is None:
        return None
    try:
        deadline_seconds = float(value) / 1000.0
    except (TypeError, ValueError):
        return None
    if not math.isfinite(deadline_seconds):
        return None

    remaining = deadline_seconds - wall_clock() - CALLER_COMPLETION_RESERVE_SECONDS
    return monotonic_clock() + max(0.0, remaining)


def earliest_deadline(*deadlines: float | None) -> float | None:
    """Return the tightest available runtime limit."""
    available = [deadline for deadline in deadlines if deadline is not None]
    return min(available) if available else None


def get_model_deadline() -> float | None:
    """Return the current invocation's absolute monotonic model deadline."""
    return _model_deadline.get()


def set_model_deadline(deadline: float | None) -> Token:
    """Set the model deadline for the current invocation context."""
    return _model_deadline.set(deadline)


def reset_model_deadline(token: Token) -> None:
    """Restore the previous invocation context."""
    _model_deadline.reset(token)


def get_report_id() -> str | None:
    """Return the report handle the current invocation writes back, if any."""
    return _report_id.get()


def set_report_id(report_id: object) -> Token:
    """Scope a well-formed report handle to the current invocation; ignore others."""
    valid = isinstance(report_id, str) and REPORT_ID_PATTERN.fullmatch(report_id)
    return _report_id.set(report_id if valid else None)


def reset_report_id(token: Token) -> None:
    """Restore the previous invocation context."""
    _report_id.reset(token)


def parse_retry_after(header_value: str | None, *, now: float | None = None) -> float | None:
    """Parse an HTTP Retry-After header (delta-seconds or RFC 9110 HTTP-date) into seconds."""
    if not isinstance(header_value, str):
        return None
    raw = header_value.strip()
    if not raw:
        return None
    try:
        delta = float(raw)
    except ValueError:
        delta = None
    if delta is not None:
        if not math.isfinite(delta) or delta < 0:
            return None
        return delta
    try:
        parsed = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    current = time.time() if now is None else now
    return max(0.0, parsed.timestamp() - current)
