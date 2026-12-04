from __future__ import annotations

import json
from dataclasses import dataclass, field

import pytest
import requests

import config
import core.agent as agent_mod
import mimo_client
from core.cancellation import StreamCancelled


class FakeClock:
    def __init__(self, now: float = 0.0):
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@dataclass
class FakeResponse:
    status_code: int = 200
    headers: dict = field(default_factory=dict)
    json_data: dict | None = None
    lines: list = field(default_factory=list)
    clock: FakeClock | None = None
    first_line_delay: float = 0.0
    close_error: Exception | None = None
    json_error: Exception | None = None
    closed: bool = False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)

    def json(self):
        if self.json_error is not None:
            raise self.json_error
        return self.json_data

    def iter_lines(self):
        if self.first_line_delay and self.lines and self.clock is not None:
            self.clock.advance(self.first_line_delay)
            self.first_line_delay = 0.0
        for line in self.lines:
            if isinstance(line, Exception):
                raise line
            yield line

    def close(self):
        if self.close_error is not None:
            raise self.close_error
        self.closed = True


def _http_error(status_code: int) -> requests.HTTPError:
    response = FakeResponse(status_code=status_code)
    return requests.HTTPError(f"HTTP {status_code}", response=response)


def _stream_line(content: str) -> bytes:
    data = json.dumps({"choices": [{"delta": {"content": content}}]})
    return f"data: {data}".encode("utf-8")


def _message_response(content: str = "ok") -> FakeResponse:
    return FakeResponse(json_data={"choices": [{"message": {"content": content}}]})


def _registry(clock: FakeClock, **overrides):
    from core.provider_resilience import CircuitBreakerRegistry

    settings = dict(
        enabled=True,
        window_size=20,
        minimum_calls=5,
        failure_rate_threshold=0.5,
        slow_call_rate_threshold=0.6,
        slow_call_seconds=15.0,
        open_seconds=30.0,
        half_open_calls=2,
        clock=clock,
    )
    settings.update(overrides)
    return CircuitBreakerRegistry(**settings)


def _trip_breaker(breaker, count=5):
    for _ in range(count):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_failure(permit)

def test_resilience_config_has_safe_defaults():
    assert config.LLM_CIRCUIT_BREAKER_ENABLED is True
    assert config.LLM_CIRCUIT_BREAKER_WINDOW_SIZE == 20
    assert config.LLM_CIRCUIT_BREAKER_MINIMUM_CALLS == 5
    assert config.LLM_CIRCUIT_BREAKER_FAILURE_RATE_THRESHOLD == 0.5
    assert config.LLM_CIRCUIT_BREAKER_SLOW_RATE_THRESHOLD == 0.6
    assert config.LLM_CIRCUIT_BREAKER_SLOW_CALL_SECONDS == 15.0
    assert config.LLM_CIRCUIT_BREAKER_OPEN_SECONDS == 30.0
    assert config.LLM_CIRCUIT_BREAKER_HALF_OPEN_CALLS == 2
    assert config.LLM_RETRY_BACKOFF_MAX_SECONDS == 5.0
    assert config.LLM_RETRY_JITTER == "full"


def test_breaker_opens_after_failure_rate_threshold():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(
        clock=clock, minimum_calls=5, window_size=20,
        failure_rate_threshold=0.5, slow_call_rate_threshold=0.6,
    )
    for _ in range(5):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_failure(permit)

    assert breaker.state == CircuitState.OPEN
    assert breaker.snapshot().failure_rate == 1.0


def test_breaker_opens_when_slow_rate_reaches_threshold():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(
        clock=clock, minimum_calls=5, window_size=20,
        slow_call_rate_threshold=0.6, slow_call_seconds=15.0,
    )
    for _ in range(5):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_success(permit, latency_seconds=16.0)

    assert breaker.state == CircuitState.OPEN
    assert breaker.snapshot().slow_call_rate == 1.0


def test_ignored_results_do_not_dilute_or_trip_breaker():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    breaker = EndpointCircuitBreaker(clock=FakeClock(), minimum_calls=5)
    for _ in range(10):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_ignored(permit)

    assert breaker.state == CircuitState.CLOSED
    assert breaker.snapshot().total_calls == 0


def test_half_open_limits_probes_and_recovers_only_after_all_success():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(
        clock=clock, minimum_calls=5, open_seconds=30.0, half_open_calls=2,
    )
    _trip_breaker(breaker)
    assert breaker.state == CircuitState.OPEN

    clock.advance(30.0)
    first_probe = breaker.acquire_request()
    second_probe = breaker.acquire_request()
    assert first_probe is not None
    assert second_probe is not None
    assert breaker.acquire_request() is None
    assert breaker.state == CircuitState.HALF_OPEN

    breaker.record_success(first_probe, latency_seconds=1.0)
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.record_success(second_probe, latency_seconds=1.0)
    assert breaker.state == CircuitState.CLOSED


def test_half_open_failure_reopens_breaker():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(clock=clock, minimum_calls=5, open_seconds=30.0)
    _trip_breaker(breaker)

    clock.advance(30.0)
    probe = breaker.acquire_request()
    assert probe is not None
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.record_failure(probe)
    assert breaker.state == CircuitState.OPEN


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (_http_error(400), "ignored"),
        (_http_error(422), "ignored"),
        (_http_error(401), "auth"),
        (_http_error(402), "auth"),
        (_http_error(403), "auth"),
        (_http_error(408), "transient"),
        (_http_error(429), "transient"),
        (_http_error(500), "transient"),
        (requests.Timeout("timeout"), "transient"),
        (requests.ConnectionError("connection"), "transient"),
        (StreamCancelled(), "ignored"),
    ],
)
def test_error_classification(error, expected):
    from core.provider_resilience import classify_exception

    assert classify_exception(error).value == expected


def test_backoff_honors_numeric_retry_after_cap_and_jitter_modes():
    from core.provider_resilience import calculate_backoff

    assert calculate_backoff(1, base_seconds=1.0, max_seconds=5.0, retry_after=9.0) == 5.0
    assert calculate_backoff(
        3, base_seconds=1.0, max_seconds=5.0, jitter="full", rng=lambda: 0.3125,
    ) == 1.25
    assert calculate_backoff(
        3, base_seconds=1.0, max_seconds=5.0, jitter="equal", rng=lambda: 0.5,
    ) == 3.0


def test_registry_forced_probe_chooses_earliest_open_endpoint():
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    first = EndpointKey("http://first/v1", "m1")
    second = EndpointKey("http://second/v1", "m2")
    _trip_breaker(registry.breaker_for(first))
    clock.advance(1.0)
    _trip_breaker(registry.breaker_for(second))

    permit = registry.forced_probe([second, first])
    assert permit is not None
    assert permit.key == first


def test_stale_closed_result_cannot_close_new_half_open_state():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(
        clock=clock, minimum_calls=5, open_seconds=30.0, half_open_calls=2,
    )
    old_permit = breaker.acquire_request()
    assert old_permit is not None
    for _ in range(5):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_failure(permit)
    assert breaker.state == CircuitState.OPEN

    clock.advance(30.0)
    probe = breaker.acquire_request()
    assert probe is not None
    assert breaker.state == CircuitState.HALF_OPEN
    breaker.record_success(old_permit, latency_seconds=1.0)

    snapshot = breaker.snapshot()
    assert snapshot.state == CircuitState.HALF_OPEN
    assert snapshot.half_open_in_flight == 1


def test_stale_closed_failure_cannot_reopen_new_half_open_state():
    from core.provider_resilience import CircuitState, EndpointCircuitBreaker

    clock = FakeClock()
    breaker = EndpointCircuitBreaker(
        clock=clock, minimum_calls=5, open_seconds=30.0, half_open_calls=2,
    )
    old_permit = breaker.acquire_request()
    assert old_permit is not None
    _trip_breaker(breaker)
    assert breaker.state == CircuitState.OPEN

    clock.advance(30.0)
    probe = breaker.acquire_request()
    assert probe is not None
    breaker.record_failure(old_permit, reason="stale_old_closed_failure")

    snapshot = breaker.snapshot()
    assert snapshot.state == CircuitState.HALF_OPEN
    assert snapshot.half_open_in_flight == 1

def test_breaker_rejects_minimum_calls_larger_than_window():
    from core.provider_resilience import EndpointCircuitBreaker

    with pytest.raises(ValueError, match="minimum_calls"):
        EndpointCircuitBreaker(clock=FakeClock(), window_size=3, minimum_calls=5)

def _make_agent(monkeypatch, clock, registry, *, primary="http://primary", fallback="http://fallback", retries=2):
    monkeypatch.setattr(agent_mod, "LLM_RETRY_PER_ENDPOINT", retries)
    monkeypatch.setattr(agent_mod, "LLM_RETRY_BACKOFF_SECONDS", 1.0)
    monkeypatch.setattr(agent_mod, "LLM_RETRY_BACKOFF_MAX_SECONDS", 5.0)
    monkeypatch.setattr(agent_mod, "FALLBACK_LLM_BASE_URL", fallback)
    monkeypatch.setattr(agent_mod, "FALLBACK_LLM_API_KEY", "fallback-key")
    monkeypatch.setattr(agent_mod, "FALLBACK_LLM_MODEL", "fallback-model")
    monkeypatch.setattr(agent_mod, "FALLBACK_LLM_EFFORT", "")
    sleeps = []
    agent = agent_mod.Agent(
        "resilience-test",
        "",
        [],
        primary,
        "primary-key",
        "primary-model",
        use_configured_slot=False,
        allow_fallback=True,
        circuit_registry=registry,
        clock=clock,
        sleep_fn=sleeps.append,
    )
    return agent, sleeps


@pytest.mark.parametrize("status_code", [401, 402, 403])
def test_agent_auth_error_skips_primary_retry_and_uses_fallback(monkeypatch, status_code):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if len(calls) == 1:
            return FakeResponse(status_code=status_code)
        return _message_response("fallback-ok")

    monkeypatch.setattr(agent_mod.requests, "post", post)
    result = agent._call_llm([])

    assert result["content"] == "fallback-ok"
    assert calls == ["http://primary/chat/completions", "http://fallback/chat/completions"]
    assert sleeps == []
    assert registry.breaker_for(EndpointKey("http://primary", "primary-model")).state == CircuitState.OPEN


def test_agent_half_open_permit_released_on_malformed_success_response(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)
    endpoint = EndpointKey("http://primary", "primary-model")
    registry.breaker_for(endpoint).force_open("test_prepare")
    clock.advance(30.0)

    def post(url, **kwargs):
        return FakeResponse(json_data={})

    monkeypatch.setattr(agent_mod.requests, "post", post)
    with pytest.raises(KeyError):
        agent._call_llm([])

    snapshot = registry.breaker_for(endpoint).snapshot()
    assert snapshot.state == CircuitState.OPEN
    assert snapshot.half_open_in_flight == 0

def test_agent_half_open_permit_released_when_close_raises(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)
    endpoint = EndpointKey("http://primary", "primary-model")
    registry.breaker_for(endpoint).force_open("test_prepare")
    clock.advance(30.0)

    def post(url, **kwargs):
        return FakeResponse(
            json_data={},
            close_error=RuntimeError("close failed"),
        )

    monkeypatch.setattr(agent_mod.requests, "post", post)
    with pytest.raises(KeyError):
        agent._call_llm([])

    snapshot = registry.breaker_for(endpoint).snapshot()
    assert snapshot.state == CircuitState.OPEN
    assert snapshot.half_open_in_flight == 0


def test_stream_permit_released_and_close_error_does_not_override_stream_error(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)
    endpoint = EndpointKey("http://primary", "primary-model")
    registry.breaker_for(endpoint).force_open("test_prepare")
    clock.advance(30.0)

    def post(url, **kwargs):
        return FakeResponse(
            lines=[_stream_line("partial"), requests.ConnectionError("cut")],
            close_error=RuntimeError("close failed"),
        )

    monkeypatch.setattr(agent_mod.requests, "post", post)
    events = list(agent._call_llm_stream_events([]))

    assert events[0] == ("chunk", "partial")
    assert events[-1][0] == "error"
    snapshot = registry.breaker_for(endpoint).snapshot()
    assert snapshot.state == CircuitState.OPEN
    assert snapshot.half_open_in_flight == 0

def test_agent_open_primary_is_skipped_without_wait(monkeypatch):
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    primary = EndpointKey("http://primary", "primary-model")
    _trip_breaker(registry.breaker_for(primary))
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return _message_response("fallback-ok")

    monkeypatch.setattr(agent_mod.requests, "post", post)
    result = agent._call_llm([])

    assert result["content"] == "fallback-ok"
    assert calls == ["http://fallback/chat/completions"]
    assert sleeps == []


def test_agent_transient_failure_retries_before_failover(monkeypatch):
    clock = FakeClock()
    registry = _registry(clock)
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if "fallback" not in url:
            return FakeResponse(status_code=503)
        return _message_response("fallback-ok")

    monkeypatch.setattr(agent_mod.requests, "post", post)
    result = agent._call_llm([])

    assert result["content"] == "fallback-ok"
    assert calls == [
        "http://primary/chat/completions",
        "http://primary/chat/completions",
        "http://fallback/chat/completions",
    ]
    assert len(sleeps) == 1


def test_agent_retry_after_header_controls_injected_sleep(monkeypatch):
    clock = FakeClock()
    registry = _registry(clock)
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if "fallback" not in url:
            return FakeResponse(status_code=429, headers={"Retry-After": "4.5"})
        return _message_response("fallback-ok")

    monkeypatch.setattr(agent_mod.requests, "post", post)
    result = agent._call_llm([])

    assert result["content"] == "fallback-ok"
    assert sleeps == [4.5]

@pytest.mark.parametrize("status_code", [400, 422])
def test_agent_400_and_422_are_ignored_and_do_not_retry_or_failover(monkeypatch, status_code):
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return FakeResponse(status_code=status_code)

    monkeypatch.setattr(agent_mod.requests, "post", post)
    result = agent._call_llm([])

    assert "调用失败" in result["content"]
    assert calls == ["http://primary/chat/completions"]
    assert sleeps == []
    breakdown = registry.breaker_for(EndpointKey("http://primary", "primary-model")).snapshot()
    assert breakdown.total_calls == 0


def test_agent_stream_cancelled_is_ignored_without_retry(monkeypatch):
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        raise StreamCancelled()

    monkeypatch.setattr(agent_mod.requests, "post", post)
    with pytest.raises(StreamCancelled):
        list(agent._call_llm_stream_events([]))

    assert calls == ["http://primary/chat/completions"]
    assert sleeps == []
    breakdown = registry.breaker_for(EndpointKey("http://primary", "primary-model")).snapshot()
    assert breakdown.total_calls == 0


def test_agent_nonstream_total_latency_above_threshold_counts_as_slow(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)

    def post(url, **kwargs):
        clock.advance(16.0)
        return _message_response("slow-ok")

    monkeypatch.setattr(agent_mod.requests, "post", post)
    breaker = registry.breaker_for(EndpointKey("http://primary", "primary-model"))
    for _ in range(5):
        assert agent._call_llm([])["content"] == "slow-ok"

    assert breaker.state == CircuitState.OPEN
    assert breaker.snapshot().slow_call_rate >= 0.6


def test_retry_after_header_is_parsed_from_http_error():
    from core.provider_resilience import retry_after_seconds

    response = FakeResponse(status_code=429, headers={"Retry-After": "4.5"})
    error = requests.HTTPError("rate limited", response=response)
    assert retry_after_seconds(error) == 4.5

def test_stream_failover_before_first_token(monkeypatch):
    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if "fallback" not in url:
            return FakeResponse(status_code=503)
        return FakeResponse(lines=[_stream_line("fallback-token"), b"data: [DONE]"])

    monkeypatch.setattr(agent_mod.requests, "post", post)
    events = list(agent._call_llm_stream_events([]))

    assert events == [("chunk", "fallback-token")]
    assert calls == [
        "http://primary/chat/completions",
        "http://primary/chat/completions",
        "http://fallback/chat/completions",
    ]


def test_stream_after_emitted_never_replays_or_fails_over(monkeypatch):
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return FakeResponse(lines=[_stream_line("partial"), requests.ConnectionError("cut")])

    monkeypatch.setattr(agent_mod.requests, "post", post)
    events = list(agent._call_llm_stream_events([]))

    assert events[0] == ("chunk", "partial")
    assert events[-1][0] == "error"
    assert calls == ["http://primary/chat/completions"]
    assert registry.breaker_for(EndpointKey("http://primary", "primary-model")).snapshot().failure_calls == 1


def test_stream_ttft_above_threshold_counts_as_slow(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)

    def post(url, **kwargs):
        return FakeResponse(
            lines=[_stream_line("slow-token"), b"data: [DONE]"],
            clock=clock,
            first_line_delay=16.0,
        )

    monkeypatch.setattr(agent_mod.requests, "post", post)
    breaker = registry.breaker_for(EndpointKey("http://primary", "primary-model"))
    for _ in range(5):
        assert list(agent._call_llm_stream_events([])) == [("chunk", "slow-token")]

    assert breaker.state == CircuitState.OPEN
    assert breaker.snapshot().slow_call_rate >= 0.6


def test_agent_forced_probe_when_all_candidates_are_open(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    primary_key = EndpointKey("http://primary", "primary-model")
    fallback_key = EndpointKey("http://fallback", "fallback-model")
    for key in (primary_key, fallback_key):
        _trip_breaker(registry.breaker_for(key))
    agent, _sleeps = _make_agent(monkeypatch, clock, registry, retries=1)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return FakeResponse(lines=[_stream_line("probe"), b"data: [DONE]"])

    monkeypatch.setattr(agent_mod.requests, "post", post)
    events = list(agent._call_llm_stream_events([]))

    assert events == [("chunk", "probe")]
    assert calls == ["http://primary/chat/completions"]
    assert registry.breaker_for(primary_key).state == CircuitState.HALF_OPEN


def _make_vision(monkeypatch, clock, registry):
    monkeypatch.setattr(mimo_client, "VISION_CACHE", False)
    monkeypatch.setattr(mimo_client, "VISION_RETRY_PER_PROVIDER", 2)
    monkeypatch.setitem(mimo_client._PROVIDERS, "opendesign", {
        "base_url": "http://vision-primary",
        "api_key": "primary",
        "model": "vision-primary-model",
    })
    monkeypatch.setitem(mimo_client._PROVIDERS, "mimo", {
        "base_url": "http://vision-backup",
        "api_key": "backup",
        "model": "vision-backup-model",
    })
    sleeps = []
    client = mimo_client.VisionClient(
        "opendesign",
        fallback_providers=["mimo"],
        circuit_registry=registry,
        clock=clock,
        sleep_fn=sleeps.append,
    )
    monkeypatch.setattr(client, "_encode_image", lambda _path: "encoded-image")
    return client, sleeps


def test_vision_402_opens_primary_and_fails_over_to_backup(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    client, sleeps = _make_vision(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if "vision-primary" in url:
            return FakeResponse(status_code=402)
        return FakeResponse(json_data={"choices": [{"message": {"content": "backup result"}}]})

    monkeypatch.setattr(mimo_client.requests, "post", post)
    result = client.analyze("image.jpg", "prompt")

    assert result == "backup result"
    assert calls == ["http://vision-primary/chat/completions", "http://vision-backup/chat/completions"]
    assert sleeps == []
    assert registry.breaker_for(EndpointKey("http://vision-primary", "vision-primary-model")).state == CircuitState.OPEN


def test_vision_transient_retry_then_failover_uses_same_registry(monkeypatch):
    from core.provider_resilience import EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    client, sleeps = _make_vision(monkeypatch, clock, registry)
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        if "vision-primary" in url:
            return FakeResponse(status_code=500)
        return FakeResponse(json_data={"choices": [{"message": {"content": "backup result"}}]})

    monkeypatch.setattr(mimo_client.requests, "post", post)
    result = client.analyze("image.jpg", "prompt")

    assert result == "backup result"
    assert calls == [
        "http://vision-primary/chat/completions",
        "http://vision-primary/chat/completions",
        "http://vision-backup/chat/completions",
    ]
    assert len(sleeps) == 1
    primary = registry.breaker_for(EndpointKey("http://vision-primary", "vision-primary-model"))
    backup = registry.breaker_for(EndpointKey("http://vision-backup", "vision-backup-model"))
    assert primary.snapshot().failure_calls == 2
    assert backup.snapshot().success_calls == 1


def test_vision_transient_retry_skip_still_raises_original_error(monkeypatch):
    clock = FakeClock()
    registry = _registry(clock, minimum_calls=1)
    monkeypatch.setattr(mimo_client, "VISION_CACHE", False)
    monkeypatch.setattr(mimo_client, "VISION_RETRY_PER_PROVIDER", 2)
    monkeypatch.setitem(mimo_client._PROVIDERS, "opendesign", {
        "base_url": "http://vision-primary",
        "api_key": "primary",
        "model": "vision-primary-model",
    })
    client = mimo_client.VisionClient(
        "opendesign",
        fallback_providers=[],
        circuit_registry=registry,
        clock=clock,
        sleep_fn=lambda _delay: None,
    )
    monkeypatch.setattr(client, "_encode_image", lambda _path: "encoded-image")

    def post(url, **kwargs):
        return FakeResponse(status_code=500)

    monkeypatch.setattr(mimo_client.requests, "post", post)
    with pytest.raises(requests.HTTPError, match="500"):
        client.analyze("image.jpg", "prompt")


def test_vision_half_open_permit_released_on_malformed_success_response(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    monkeypatch.setattr(mimo_client, "VISION_CACHE", False)
    monkeypatch.setattr(mimo_client, "VISION_RETRY_PER_PROVIDER", 2)
    monkeypatch.setitem(mimo_client._PROVIDERS, "opendesign", {
        "base_url": "http://vision-primary",
        "api_key": "primary",
        "model": "vision-primary-model",
    })
    client = mimo_client.VisionClient(
        "opendesign",
        fallback_providers=[],
        circuit_registry=registry,
        clock=clock,
        sleep_fn=lambda _delay: None,
    )
    endpoint = EndpointKey("http://vision-primary", "vision-primary-model")
    registry.breaker_for(endpoint).force_open("test_prepare")
    clock.advance(30.0)
    monkeypatch.setattr(client, "_encode_image", lambda _path: "encoded-image")

    def post(url, **kwargs):
        return FakeResponse(json_data={})

    monkeypatch.setattr(mimo_client.requests, "post", post)
    with pytest.raises(KeyError):
        client.analyze("image.jpg", "prompt")

    snapshot = registry.breaker_for(endpoint).snapshot()
    assert snapshot.state == CircuitState.OPEN
    assert snapshot.half_open_in_flight == 0

def test_vision_half_open_permit_released_when_close_raises(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    monkeypatch.setattr(mimo_client, "VISION_CACHE", False)
    monkeypatch.setattr(mimo_client, "VISION_RETRY_PER_PROVIDER", 2)
    monkeypatch.setitem(mimo_client._PROVIDERS, "opendesign", {
        "base_url": "http://vision-primary",
        "api_key": "primary",
        "model": "vision-primary-model",
    })
    client = mimo_client.VisionClient(
        "opendesign",
        fallback_providers=[],
        circuit_registry=registry,
        clock=clock,
        sleep_fn=lambda _delay: None,
    )
    endpoint = EndpointKey("http://vision-primary", "vision-primary-model")
    registry.breaker_for(endpoint).force_open("test_prepare")
    clock.advance(30.0)
    monkeypatch.setattr(client, "_encode_image", lambda _path: "encoded-image")

    def post(url, **kwargs):
        return FakeResponse(
            json_error=RuntimeError("bad-json"),
            close_error=RuntimeError("close failed"),
        )

    monkeypatch.setattr(mimo_client.requests, "post", post)
    with pytest.raises(RuntimeError, match="bad-json"):
        client.analyze("image.jpg", "prompt")

    snapshot = registry.breaker_for(endpoint).snapshot()
    assert snapshot.state == CircuitState.OPEN
    assert snapshot.half_open_in_flight == 0

def test_vision_all_open_providers_force_single_probe(monkeypatch):
    from core.provider_resilience import CircuitState, EndpointKey

    clock = FakeClock()
    registry = _registry(clock)
    client, _sleeps = _make_vision(monkeypatch, clock, registry)
    for spec in client.providers:
        registry.breaker_for(client._endpoint_key(spec)).force_open("test_prepare")
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        return FakeResponse(json_data={"choices": [{"message": {"content": "probe"}}]})

    monkeypatch.setattr(mimo_client.requests, "post", post)
    assert client.analyze("image.jpg", "prompt") == "probe"
    assert calls == ["http://vision-primary/chat/completions"]
    primary = registry.breaker_for(EndpointKey("http://vision-primary", "vision-primary-model"))
    assert primary.state == CircuitState.HALF_OPEN

def test_vision_raises_after_all_providers_fail(monkeypatch):
    clock = FakeClock()
    registry = _registry(clock)
    client, _sleeps = _make_vision(monkeypatch, clock, registry)

    def post(url, **kwargs):
        return FakeResponse(status_code=500)

    monkeypatch.setattr(mimo_client.requests, "post", post)
    with pytest.raises(requests.HTTPError):
        client.analyze("image.jpg", "prompt")

def test_vision_single_argument_constructor_remains_compatible(monkeypatch):
    monkeypatch.setitem(mimo_client._PROVIDERS, "opendesign", {
        "base_url": "http://vision-primary",
        "api_key": "primary",
        "model": "vision-primary-model",
    })
    client = mimo_client.VisionClient("opendesign")
    assert client.provider == "opendesign"
    assert client.model == "vision-primary-model"
