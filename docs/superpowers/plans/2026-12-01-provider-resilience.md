# Provider Resilience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Add endpoint-level circuit breaking, graded errors, jittered retry, pre-first-token failover for LLM and vision calls without changing Java, SSE, or graph contracts.

**Architecture:** A standard-library `provider_resilience` module owns state, window statistics, decisions, forced probes, error classification, and backoff. `Agent` and `VisionClient` remain thin adapters around their existing request loops and share one registry.

**Tech Stack:** Python 3.11, `requests`, `threading`, `collections.deque`, `pytest`, fake clocks.

## Global Constraints

- Do not modify Java files, `ai-module/server.py`, or `ai-module/core/assistant_graph.py`.
- Do not change SSE `data:` events.
- No new heavy runtime dependency.
- No real sleeps in resilience tests.
- Preserve `emitted=True` stream semantics: record and stop, never retry or replay.
- Preserve `VisionClient("opendesign")` compatibility.

---

### Task 1: Resilience Core

**Files:**
- Create: `ai-module/core/provider_resilience.py`
- Test: `ai-module/tests/test_provider_resilience.py`

**Interfaces:**
- Produces: `EndpointKey`, `CircuitState`, `CallDisposition`, `CircuitPermit`, `EndpointCircuitBreaker`, `CircuitBreakerRegistry`, `classify_exception`, `retry_after_seconds`, `calculate_backoff`, `get_circuit_breaker_registry`.
- Consumes: `requests.RequestException`, `core.cancellation.StreamCancelled`, `core.trace.get_trace_id`.

- [x] **Step 1: Write failing core tests**

```python
def test_breaker_opens_after_failure_rate_threshold(fake_clock):
    breaker = EndpointCircuitBreaker(clock=fake_clock, minimum_calls=5, window_size=20)
    for _ in range(5):
        permit = breaker.acquire_request()
        assert permit is not None
        breaker.record_failure(permit)
    assert breaker.state == CircuitState.OPEN
```

Add tests for slow-rate opening, ignored outcomes, auth force-open, fake-clock cooldown/half-open recovery/failure, forced probe selection, Retry-After cap, and full/equal jitter with deterministic random functions.

- [x] **Step 2: Run tests to verify RED**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'breaker or backoff'`
Expected: import failure because `core.provider_resilience` does not exist.

- [x] **Step 3: Implement the core state machine and helpers**

Implement a lock-protected deque window, state transitions, half-open probe accounting, ignored outcomes, structured logs, registry isolation, forced probe selection, request exception grading, and capped jittered backoff.

- [x] **Step 4: Run tests to verify GREEN**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'breaker or backoff'`
Expected: PASS.

### Task 2: Safe Configuration

**Files:**
- Modify: `ai-module/config.py`
- Modify: `ai-module/.env.example`
- Test: `ai-module/tests/test_provider_resilience.py`

**Interfaces:**
- Produces: `LLM_CIRCUIT_BREAKER_ENABLED`, window/minimum/rate/slow/cooldown/half-open settings, jitter settings, vision retry/fallback settings.

- [x] **Step 1: Write failing configuration test**

```python
def test_resilience_config_has_safe_defaults(monkeypatch):
    import config
    assert config.LLM_CIRCUIT_BREAKER_WINDOW_SIZE == 20
    assert config.LLM_CIRCUIT_BREAKER_SLOW_CALL_SECONDS == 15.0
```

- [x] **Step 2: Run test to verify RED**

Run: `python -m pytest -q tests/test_provider_resilience.py::test_resilience_config_has_safe_defaults`
Expected: FAIL with missing attribute.

- [x] **Step 3: Add environment-backed defaults**

Add safe defaults and validation using existing `_env_bool` conventions; document them in `.env.example`.

- [x] **Step 4: Run test to verify GREEN**

Run: `python -m pytest -q tests/test_provider_resilience.py::test_resilience_config_has_safe_defaults`
Expected: PASS.

### Task 3: Agent Integration

**Files:**
- Modify: `ai-module/core/agent.py`
- Test: `ai-module/tests/test_provider_resilience.py`

**Interfaces:**
- Consumes: registry decision/record APIs and config settings.
- Produces: skips for OPEN endpoints, auth endpoint jump, TTFT slow recording, all-open forced probe, and emitted-stream stop guard.

- [x] **Step 1: Write failing integration tests**

```python
def test_auth_error_skips_primary_retry_and_uses_fallback(...):
    agent = Agent(..., circuit_registry=registry, sleep_fn=lambda _: None)
    result = agent._call_llm([])
    assert [url for url in calls] == [primary, fallback]

def test_emitted_stream_error_does_not_replay(...):
    events = list(agent._call_llm_stream_events([]))
    assert events == [("chunk", "partial"), ("error", ANY)]
    assert calls == [primary]
```

Add fake-clock TTFT slow-call, OPEN skip, transient retry/failover, 400/422 ignore, and all-open forced-probe tests.

- [x] **Step 2: Run tests to verify RED**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'agent or stream'`
Expected: FAIL because Agent does not consult the registry.

- [x] **Step 3: Integrate registry decisions and result recording**

Keep `_attempt_plan` and outer loops. Add per-attempt permit selection, safe endpoint skipping, auth direct jump, classified retry/backoff, total/TTFT latency recording, and trace-linked structured logs.

- [x] **Step 4: Run tests to verify GREEN**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'agent or stream'`
Expected: PASS.

### Task 4: Vision Integration

**Files:**
- Modify: `ai-module/mimo_client.py`
- Test: `ai-module/tests/test_provider_resilience.py`

**Interfaces:**
- Produces: `VisionClient(provider=None, fallback_providers=None, circuit_registry=None, clock=..., sleep_fn=...)`.
- Consumes: same resilience registry and provider `_PROVIDERS` table.

- [x] **Step 1: Write failing vision tests**

```python
def test_vision_402_opens_primary_and_fails_over(...):
    client = VisionClient("opendesign", fallback_providers=["mimo"], ...)
    assert client.analyze("image.jpg", "prompt") == "backup result"
    assert primary_breaker.state == CircuitState.OPEN
    assert backup_breaker.snapshot().failure_calls == 0
```

Add transient retry then failover and both-provider failure tests. Disable cache in tests.

- [x] **Step 2: Run tests to verify RED**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'vision'`
Expected: FAIL because VisionClient has no fallback/resilience behavior.

- [x] **Step 3: Implement provider-chain resilience**

Validate primary and usable fallbacks, encode once, loop providers with per-provider retries, consult the shared registry, honor auth/transient classification, cache per model, and raise the final failure when every provider fails.

- [x] **Step 4: Run tests to verify GREEN**

Run: `python -m pytest -q tests/test_provider_resilience.py -k 'vision'`
Expected: PASS.

### Task 5: Regression and Evidence

**Files:**
- Create: `.workflow/evidence/2026-12-01-provider-resilience-report.md`
- Modify: `.workflow/project-status.md`, `.workflow/decisions.md`

- [x] **Step 1: Run focused suite**

Run: `python -m pytest -q tests/test_provider_resilience.py tests/test_model_slots.py tests/test_semantic_verifier.py`
Expected: PASS.

- [x] **Step 2: Run CI-equivalent suite**

Run in `ai-module/` with dummy keys: `python -m pytest -q --ignore=tests/test_memory_store.py`
Expected: PASS with zero failures.

- [x] **Step 3: Check red-line scope**

Run: `git diff --name-only`
Expected: no Java, `server.py`, or `assistant_graph.py` changes.

- [x] **Step 4: Read-only verification subagent**

Provide contract, changed files, and commands. Require conclusion, exit codes, failures, acceptance checks, and evidence paths.

- [x] **Step 5: Completion report and status update**

Record implementation, commands, results, residual risks, next action, and update project state.
