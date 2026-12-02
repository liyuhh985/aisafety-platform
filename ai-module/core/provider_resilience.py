"""Lightweight endpoint-level resilience primitives.

The module deliberately uses only the Python standard library.  A breaker is
keyed by ``(base_url, model)`` and owns a count-based sliding window.  Calls
outside the window (400/422/client cancellation) never affect its statistics.
"""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Sequence

import requests

from .cancellation import StreamCancelled
from .trace import get_trace_id


logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class ErrorKind(str, Enum):
    TRANSIENT = "transient"
    AUTH = "auth"
    IGNORED = "ignored"


# A short alias keeps call sites readable while preserving one classification enum.
CallDisposition = ErrorKind


@dataclass(frozen=True, slots=True)
class EndpointKey:
    base_url: str
    model: str

    def __post_init__(self):
        object.__setattr__(self, "base_url", (self.base_url or "").strip().rstrip("/"))
        object.__setattr__(self, "model", (self.model or "").strip())


@dataclass(frozen=True, slots=True)
class CircuitSnapshot:
    state: CircuitState
    total_calls: int
    success_calls: int
    failure_calls: int
    slow_calls: int
    failure_rate: float
    slow_call_rate: float
    next_allowed_at: float
    half_open_in_flight: int


@dataclass(slots=True)
class _CallRecord:
    failed: bool
    slow: bool


def _structured_log(event: str, *, level: int = logging.INFO, **fields) -> None:
    payload = {"event": event, "trace_id": get_trace_id(), **fields}
    logger.log(level, json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str))


@dataclass(frozen=True, slots=True)
class CircuitPermit:
    """A generation-bound permission to execute one endpoint call."""

    key: EndpointKey | None
    generation: int
    state: CircuitState
    ticket: int
    tracked: bool = True


class EndpointCircuitBreaker:
    """Thread-safe CLOSED -> OPEN -> HALF_OPEN breaker for one endpoint."""

    def __init__(
        self,
        *,
        window_size: int = 20,
        minimum_calls: int = 5,
        failure_rate_threshold: float = 0.5,
        slow_call_rate_threshold: float = 0.6,
        slow_call_seconds: float = 15.0,
        open_seconds: float = 30.0,
        half_open_calls: int = 2,
        clock: Callable[[], float] = time.monotonic,
        key: EndpointKey | None = None,
    ):
        if window_size < 1:
            raise ValueError("window_size must be >= 1")
        if minimum_calls < 1:
            raise ValueError("minimum_calls must be >= 1")
        if minimum_calls > window_size:
            raise ValueError("minimum_calls must be <= window_size")
        if half_open_calls < 1:
            raise ValueError("half_open_calls must be >= 1")
        for name, value in (
            ("failure_rate_threshold", failure_rate_threshold),
            ("slow_call_rate_threshold", slow_call_rate_threshold),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0.0 and 1.0")
        if slow_call_seconds <= 0 or open_seconds <= 0:
            raise ValueError("slow_call_seconds and open_seconds must be > 0")

        self.window_size = int(window_size)
        self.minimum_calls = int(minimum_calls)
        self.failure_rate_threshold = float(failure_rate_threshold)
        self.slow_call_rate_threshold = float(slow_call_rate_threshold)
        self.slow_call_seconds = float(slow_call_seconds)
        self.open_seconds = float(open_seconds)
        self.half_open_calls = int(half_open_calls)
        self._clock = clock
        self.key = key

        self._lock = threading.Lock()
        self._records: deque[_CallRecord] = deque(maxlen=self.window_size)
        self._state = CircuitState.CLOSED
        self._generation = 1
        self._next_ticket = 0
        self._pending_tickets: set[int] = set()
        self._half_open_tickets: set[int] = set()
        self._next_allowed_at = 0.0
        self._half_open_successes = 0
        self._last_error: str = ""

    @property
    def state(self) -> CircuitState:
        with self._lock:
            return self._state

    def acquire_request(self) -> CircuitPermit | None:
        """Acquire a generation-bound call permit, or return None when refused."""
        with self._lock:
            now = self._clock()
            if self._state == CircuitState.OPEN:
                if now < self._next_allowed_at:
                    return None
                self._enter_half_open_locked(now, reason="cooldown_elapsed")
            if (self._state == CircuitState.HALF_OPEN
                    and len(self._half_open_tickets) >= self.half_open_calls):
                return None
            return self._issue_permit_locked()

    def force_probe(self) -> CircuitPermit | None:
        """Permit one bypass probe when every candidate is OPEN."""
        with self._lock:
            if self._state != CircuitState.OPEN:
                return None
            now = self._clock()
            self._enter_half_open_locked(now, reason="all_candidates_open")
            return self._issue_permit_locked()

    def record_success(self, permit: CircuitPermit, latency_seconds: float) -> None:
        with self._lock:
            if not self._consume_permit_locked(permit):
                return
            now = self._clock()
            if self._state == CircuitState.HALF_OPEN:
                self._half_open_successes += 1
                if (self._half_open_successes >= self.half_open_calls
                        and not self._half_open_tickets):
                    self._records.clear()
                    self._state = CircuitState.CLOSED
                    self._generation += 1
                    self._pending_tickets.clear()
                    self._next_allowed_at = 0.0
                    self._half_open_successes = 0
                    self._log_transition(CircuitState.CLOSED, reason="half_open_probes_succeeded")
                return

            if self._state == CircuitState.CLOSED:
                self._records.append(_CallRecord(
                    failed=False,
                    slow=float(latency_seconds) > self.slow_call_seconds,
                ))
                self._evaluate_closed_locked(now)

    def record_failure(self, permit: CircuitPermit, reason: str = "") -> None:
        with self._lock:
            if not self._consume_permit_locked(permit):
                return
            now = self._clock()
            if self._state == CircuitState.HALF_OPEN:
                self._last_error = reason
                self._open_locked(now, reason=reason or "half_open_probe_failed")
                return
            if self._state == CircuitState.CLOSED:
                self._records.append(_CallRecord(failed=True, slow=False))
                self._evaluate_closed_locked(now, reason=reason)

    def record_ignored(self, permit: CircuitPermit) -> None:
        """Release a permit without adding a statistical sample."""
        with self._lock:
            self._consume_permit_locked(permit)

    def force_open(self, reason: str = "forced_open", permit: CircuitPermit | None = None) -> None:
        with self._lock:
            if permit is not None and not self._consume_permit_locked(permit):
                return
            self._open_locked(self._clock(), reason=reason)

    def snapshot(self) -> CircuitSnapshot:
        with self._lock:
            total = len(self._records)
            failures = sum(1 for record in self._records if record.failed)
            slows = sum(1 for record in self._records if record.slow)
            return CircuitSnapshot(
                state=self._state,
                total_calls=total,
                success_calls=total - failures,
                failure_calls=failures,
                slow_calls=slows,
                failure_rate=(failures / total) if total else 0.0,
                slow_call_rate=(slows / total) if total else 0.0,
                next_allowed_at=self._next_allowed_at,
                half_open_in_flight=len(self._half_open_tickets),
            )

    def _issue_permit_locked(self) -> CircuitPermit:
        self._next_ticket += 1
        ticket = self._next_ticket
        self._pending_tickets.add(ticket)
        if self._state == CircuitState.HALF_OPEN:
            self._half_open_tickets.add(ticket)
        return CircuitPermit(
            key=self.key,
            generation=self._generation,
            state=self._state,
            ticket=ticket,
        )

    def _consume_permit_locked(self, permit: CircuitPermit) -> bool:
        if not permit.tracked:
            return False
        if permit.generation != self._generation:
            return False
        if permit.key != self.key:
            return False
        if permit.ticket not in self._pending_tickets:
            return False
        self._pending_tickets.remove(permit.ticket)
        self._half_open_tickets.discard(permit.ticket)
        return True

    def _evaluate_closed_locked(self, now: float, reason: str = "") -> None:
        total = len(self._records)
        if total < self.minimum_calls:
            return
        failures = sum(1 for record in self._records if record.failed)
        slows = sum(1 for record in self._records if record.slow)
        failure_rate = failures / total
        slow_rate = slows / total
        if failure_rate >= self.failure_rate_threshold:
            self._last_error = reason
            self._open_locked(
                now,
                reason="failure_rate",
                failure_rate=failure_rate,
                slow_call_rate=slow_rate,
            )
        elif slow_rate >= self.slow_call_rate_threshold:
            self._last_error = reason
            self._open_locked(
                now,
                reason="slow_call_rate",
                failure_rate=failure_rate,
                slow_call_rate=slow_rate,
            )

    def _open_locked(self, now: float, *, reason: str, **fields) -> None:
        self._state = CircuitState.OPEN
        self._generation += 1
        self._pending_tickets.clear()
        self._half_open_tickets.clear()
        self._next_allowed_at = now + self.open_seconds
        self._half_open_successes = 0
        self._log_transition(
            CircuitState.OPEN,
            reason=reason,
            next_allowed_at=self._next_allowed_at,
            **fields,
        )

    def _enter_half_open_locked(self, now: float, *, reason: str) -> None:
        self._state = CircuitState.HALF_OPEN
        self._generation += 1
        self._records.clear()
        self._pending_tickets.clear()
        self._half_open_tickets.clear()
        self._half_open_successes = 0
        self._log_transition(CircuitState.HALF_OPEN, reason=reason, now=now)

    def _log_transition(self, state: CircuitState, *, reason: str, **fields) -> None:
        _structured_log(
            "provider_circuit_state",
            endpoint=self.key.base_url if self.key else "",
            model=self.key.model if self.key else "",
            state=state.value,
            reason=reason,
            last_error=self._last_error,
            **fields,
        )


class CircuitBreakerRegistry:
    """Process-local registry keyed by normalized ``EndpointKey``."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        window_size: int = 20,
        minimum_calls: int = 5,
        failure_rate_threshold: float = 0.5,
        slow_call_rate_threshold: float = 0.6,
        slow_call_seconds: float = 15.0,
        open_seconds: float = 30.0,
        half_open_calls: int = 2,
        clock: Callable[[], float] = time.monotonic,
    ):
        if minimum_calls > window_size:
            raise ValueError("minimum_calls must be <= window_size")
        self.enabled = bool(enabled)
        self._settings = {
            "window_size": int(window_size),
            "minimum_calls": int(minimum_calls),
            "failure_rate_threshold": float(failure_rate_threshold),
            "slow_call_rate_threshold": float(slow_call_rate_threshold),
            "slow_call_seconds": float(slow_call_seconds),
            "open_seconds": float(open_seconds),
            "half_open_calls": int(half_open_calls),
            "clock": clock,
        }
        self._lock = threading.Lock()
        self._breakers: dict[EndpointKey, EndpointCircuitBreaker] = {}

    @staticmethod
    def normalize_key(key: EndpointKey | tuple[str, str]) -> EndpointKey:
        if isinstance(key, EndpointKey):
            return key
        base_url, model = key
        return EndpointKey(base_url, model)

    def breaker_for(self, key: EndpointKey | tuple[str, str]) -> EndpointCircuitBreaker:
        normalized = self.normalize_key(key)
        with self._lock:
            breaker = self._breakers.get(normalized)
            if breaker is None:
                breaker = EndpointCircuitBreaker(key=normalized, **self._settings)
                self._breakers[normalized] = breaker
            return breaker

    def acquire(self, key: EndpointKey | tuple[str, str]) -> CircuitPermit | None:
        normalized = self.normalize_key(key)
        if not self.enabled:
            return CircuitPermit(
                key=normalized,
                generation=0,
                state=CircuitState.CLOSED,
                ticket=0,
                tracked=False,
            )
        return self.breaker_for(normalized).acquire_request()

    def record_success(self, permit: CircuitPermit, latency_seconds: float) -> None:
        if self.enabled and permit.tracked and permit.key is not None:
            self.breaker_for(permit.key).record_success(permit, latency_seconds)

    def record_failure(self, permit: CircuitPermit, reason: str = "") -> None:
        if self.enabled and permit.tracked and permit.key is not None:
            self.breaker_for(permit.key).record_failure(permit, reason)

    def record_ignored(self, permit: CircuitPermit) -> None:
        if self.enabled and permit.tracked and permit.key is not None:
            self.breaker_for(permit.key).record_ignored(permit)

    def force_open(self, permit: CircuitPermit, reason: str = "") -> None:
        if self.enabled and permit.tracked and permit.key is not None:
            self.breaker_for(permit.key).force_open(reason, permit=permit)

    def forced_probe(self, keys: Sequence[EndpointKey | tuple[str, str]]) -> CircuitPermit | None:
        """Choose the earliest-cooldown OPEN endpoint and permit one probe."""
        if not self.enabled:
            return None
        unique: list[EndpointKey] = []
        seen: set[EndpointKey] = set()
        for raw in keys:
            key = self.normalize_key(raw)
            if key not in seen:
                seen.add(key)
                unique.append(key)
        candidates = []
        for index, key in enumerate(unique):
            breaker = self.breaker_for(key)
            snapshot = breaker.snapshot()
            if snapshot.state == CircuitState.OPEN:
                candidates.append((snapshot.next_allowed_at, index, key, breaker))
        if not candidates:
            return None
        _next_at, _index, chosen, breaker = min(candidates, key=lambda item: (item[0], item[1]))
        permit = breaker.force_probe()
        if permit is None:
            return None
        _structured_log(
            "provider_circuit_forced_probe",
            level=logging.WARNING,
            endpoint=chosen.base_url,
            model=chosen.model,
            reason="all_candidates_open",
        )
        return permit

def classify_exception(exc: BaseException) -> ErrorKind:
    if isinstance(exc, StreamCancelled):
        return ErrorKind.IGNORED
    if isinstance(exc, requests.HTTPError):
        response = exc.response
        status = response.status_code if response is not None else 0
        if status in {400, 422}:
            return ErrorKind.IGNORED
        if status in {401, 402, 403}:
            return ErrorKind.AUTH
        if status in {408, 409, 425, 429} or 500 <= status <= 599:
            return ErrorKind.TRANSIENT
        return ErrorKind.IGNORED
    if isinstance(exc, requests.RequestException):
        return ErrorKind.TRANSIENT
    return ErrorKind.IGNORED


def retry_after_seconds(exc: BaseException) -> float | None:
    if not isinstance(exc, requests.HTTPError) or exc.response is None:
        return None
    headers = getattr(exc.response, "headers", {}) or {}
    raw = headers.get("Retry-After") or headers.get("retry-after")
    if raw is None:
        return None
    try:
        return max(0.0, float(str(raw).strip()))
    except (TypeError, ValueError):
        return None


def calculate_backoff(
    attempt: int,
    *,
    base_seconds: float,
    max_seconds: float = 5.0,
    retry_after: float | None = None,
    jitter: str = "full",
    rng: Callable[[], float] = random.random,
) -> float:
    """Calculate capped exponential backoff with Equal or Full Jitter."""
    if max_seconds <= 0:
        raise ValueError("max_seconds must be > 0")
    if retry_after is not None:
        return min(max(float(retry_after), 0.0), float(max_seconds))
    exponent = max(0, int(attempt) - 1)
    cap = min(max(float(base_seconds), 0.0) * (2 ** exponent), float(max_seconds))
    mode = (jitter or "full").strip().lower()
    if mode == "full":
        return cap * max(0.0, min(1.0, float(rng())))
    if mode == "equal":
        half = cap / 2.0
        return half + half * max(0.0, min(1.0, float(rng())))
    raise ValueError(f"unsupported jitter mode: {jitter!r}")


_default_registry: CircuitBreakerRegistry | None = None
_default_registry_lock = threading.Lock()


def get_circuit_breaker_registry() -> CircuitBreakerRegistry:
    """Return the process-wide shared registry, creating it lazily."""
    global _default_registry
    if _default_registry is not None:
        return _default_registry
    with _default_registry_lock:
        if _default_registry is None:
            from config import (
                LLM_CIRCUIT_BREAKER_ENABLED,
                LLM_CIRCUIT_BREAKER_FAILURE_RATE_THRESHOLD,
                LLM_CIRCUIT_BREAKER_HALF_OPEN_CALLS,
                LLM_CIRCUIT_BREAKER_MINIMUM_CALLS,
                LLM_CIRCUIT_BREAKER_OPEN_SECONDS,
                LLM_CIRCUIT_BREAKER_SLOW_CALL_SECONDS,
                LLM_CIRCUIT_BREAKER_SLOW_RATE_THRESHOLD,
                LLM_CIRCUIT_BREAKER_WINDOW_SIZE,
            )
            _default_registry = CircuitBreakerRegistry(
                enabled=LLM_CIRCUIT_BREAKER_ENABLED,
                window_size=LLM_CIRCUIT_BREAKER_WINDOW_SIZE,
                minimum_calls=LLM_CIRCUIT_BREAKER_MINIMUM_CALLS,
                failure_rate_threshold=LLM_CIRCUIT_BREAKER_FAILURE_RATE_THRESHOLD,
                slow_call_rate_threshold=LLM_CIRCUIT_BREAKER_SLOW_RATE_THRESHOLD,
                slow_call_seconds=LLM_CIRCUIT_BREAKER_SLOW_CALL_SECONDS,
                open_seconds=LLM_CIRCUIT_BREAKER_OPEN_SECONDS,
                half_open_calls=LLM_CIRCUIT_BREAKER_HALF_OPEN_CALLS,
            )
        return _default_registry


def reset_circuit_breaker_registry_for_tests() -> None:
    """Clear the lazily-created process registry (test helper)."""
    global _default_registry
    with _default_registry_lock:
        _default_registry = None


def structured_log(event: str, *, level: int = logging.INFO, **fields) -> None:
    """Public structured-log helper shared by Agent and Vision adapters."""
    _structured_log(event, level=level, **fields)
