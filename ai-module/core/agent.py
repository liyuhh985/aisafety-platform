"""Base Agent — 工具调用循环 + SSE 流式输出。"""
import json
import logging
import time
from typing import Callable, Generator

import requests

from config import (
    MIMO_MODEL_BACKUP,
    FALLBACK_LLM_BASE_URL,
    FALLBACK_LLM_API_KEY,
    FALLBACK_LLM_MODEL,
    FALLBACK_LLM_EFFORT,
    TEXT_MODEL,
    SMALL_MODEL,
    LLM_RETRY_PER_ENDPOINT,
    LLM_RETRY_BACKOFF_SECONDS,
    LLM_RETRY_BACKOFF_MAX_SECONDS,
    LLM_RETRY_JITTER,
)
from .cancellation import CancellationToken, StreamCancelled
from .provider_resilience import (
    CircuitBreakerRegistry,
    EndpointKey,
    ErrorKind,
    calculate_backoff,
    classify_exception,
    get_circuit_breaker_registry,
    retry_after_seconds,
    structured_log,
)


_SMALL_AGENT_NAMES = {
    "hazard_extract",
    "hazard_address_extract",
    "ask_slot_question",
    "rewrite_query",
}


def _is_transient(exc) -> bool:
    """只有瞬时错误才值得重试：400/401/403 这类重试多少次结果都一样。"""
    return classify_exception(exc) == ErrorKind.TRANSIENT


class Agent:
    """通用 Agent，拥有 system prompt + 工具集，自动处理 LLM ↔ Tool 循环。"""

    def __init__(
        self,
        name: str,
        system_prompt: str,
        tools: list,
        base_url: str,
        api_key: str,
        model: str = "mimo-v2.5",
        tool_choice: str = "auto",
        slot: str = "",
        temperature: float = 0.3,
        use_configured_slot: bool = True,
        allow_fallback: bool = True,
        circuit_registry: CircuitBreakerRegistry | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self.name = name
        self.system_prompt = system_prompt
        self.tools = tools
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.tool_choice = tool_choice
        self.slot = slot or ("small" if name in _SMALL_AGENT_NAMES else "text")
        self.temperature = float(temperature)
        self.use_configured_slot = bool(use_configured_slot)
        self.allow_fallback = bool(allow_fallback)
        self._tool_map = {t.name: t for t in tools}
        self._circuit_registry = circuit_registry or get_circuit_breaker_registry()
        self._clock = clock
        self._sleep = sleep_fn

    # ====== 非流式执行 ======

    def run(self, user_message: str, max_rounds: int = 5,
            history: list[dict] = None,
            cancellation: CancellationToken = None) -> str:
        """执行 Agent，返回最终文本结果。可传入历史消息。"""
        messages = [{"role": "system", "content": self.system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        for _ in range(max_rounds):
            if cancellation:
                cancellation.throw_if_cancelled()
            yield ("status", "正在分析您的咨询...")
            response = self._call_llm(messages, cancellation=cancellation)

            if response.get("content"):
                return response["content"].strip()

            tool_calls = response.get("tool_calls", [])
            if not tool_calls:
                return "Agent 未返回有效结果"

            messages.append({
                "role": "assistant", "content": None, "tool_calls": tool_calls,
            })
            for tc in tool_calls:
                if cancellation:
                    cancellation.throw_if_cancelled()
                tool_name = tc["function"]["name"]
                tool_args = json.loads(tc["function"]["arguments"])
                tool = self._tool_map.get(tool_name)
                result = tool.execute(**tool_args) if tool else f"未知工具: {tool_name}"
                messages.append({
                    "role": "tool", "tool_call_id": tc["id"], "content": result,
                })

        return "Agent 超出最大轮次"

    # ====== 流式执行 ======

    def run_stream(self, user_message: str, max_rounds: int = 5,
                   history: list[dict] = None,
                   cancellation: CancellationToken = None) -> Generator[str, None, None]:
        """兼容入口：只产出文本 token（丢弃 status）。"""
        for kind, text in self.run_stream_events(user_message, max_rounds=max_rounds,
                                                 history=history, cancellation=cancellation):
            if kind == "chunk":
                yield text

    def run_stream_events(self, user_message: str, max_rounds: int = 5,
                          history: list[dict] = None,
                          cancellation: CancellationToken = None) -> Generator[tuple, None, None]:
        """
        SSE 流式执行 Agent，产出 (kind, text) 事件。
        kind ∈ {status, chunk, done, error}
        - status: 工具执行的进度提示（供前端展示）
        - chunk:  最终文本逐 token
        """
        messages = [{"role": "system", "content": self.system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        for _ in range(max_rounds):
            if cancellation:
                cancellation.throw_if_cancelled()
            yield ("status", "正在分析您的咨询...")
            response = self._call_llm(messages, cancellation=cancellation)

            tool_calls = response.get("tool_calls", [])
            if not tool_calls:
                # 澄清追问放行：含问号且还没检索过，直接回追问，不强制调工具
                _content = response.get("content") or ""
                if (("？" in _content or "?" in _content) and not any(m.get("role") == "tool" for m in messages)):
                    # 追问直接流式返回，不逼调工具
                    emitted_q = False
                    for k, txt in self._call_llm_stream_events(messages, cancellation=cancellation):
                        yield (k, txt); emitted_q = True
                    if not emitted_q:
                        yield ("chunk", _content)
                    return
                # 还没检索过就直接给文本（例如"我来帮你检索"的空话）→ 强制模型选工具再试一次
                if not any(m.get("role") == "tool" for m in messages):
                    yield ("status", "正在调用检索工具...")
                    response = self._call_llm(messages, cancellation=cancellation,
                                              required_tool=True)
                    tool_calls = response.get("tool_calls", [])
                if not tool_calls:
                    if response.get("content"):
                        content = response["content"]
                        # 若仍是"我来帮你检索"这类空话，说明模型一直不调工具，给个降级提示
                        emitted = False
                        for k, txt in self._call_llm_stream_events(messages, cancellation=cancellation):
                            yield (k, txt); emitted = True
                        if not emitted:
                            yield ("chunk", content)
                        return
                    yield ("error", "未能生成有效结论，请补充更多信息后重试")
                    return

            messages.append({
                "role": "assistant", "content": None, "tool_calls": tool_calls,
            })
            for tc in tool_calls:
                if cancellation:
                    cancellation.throw_if_cancelled()
                tool_name = tc["function"]["name"]
                tool_args = json.loads(tc["function"]["arguments"])
                tool = self._tool_map.get(tool_name)
                if tool_name == "search_regulation":
                    yield ("status", "正在检索相关法规...")
                elif tool_name == "search_cases":
                    yield ("status", "正在检索相似案例...")
                elif tool_name:
                    yield ("status", f"正在调用 {tool_name}...")
                result = tool.execute(**tool_args) if tool else f"未知工具: {tool_name}"
                messages.append({
                    "role": "tool", "tool_call_id": tc["id"], "content": result,
                })

        yield ("error", "分析步骤较多，未能生成结论，请重试或换一种问法")

    def _call_llm_stream_events(self, messages: list,
                                cancellation: CancellationToken = None) -> Generator[tuple, None, None]:
        """流式调用 LLM，逐 token yield ('chunk', text)。

        铁律：只有首 Token 前才允许重试/换端点。一旦 emitted=True 后断流，
        只记录熔断结果并终止，绝不重放、绝不切换备用重复吐字。
        """
        plan = self._attempt_plan()
        i = 0
        while i < len(plan):
            selected = self._acquire_permitted_attempt(plan, i)
            if selected is None:
                structured_log(
                    "provider_chain_unavailable", level=logging.ERROR,
                    reason="all_candidates_open", attempts=len(plan),
                )
                yield ("error", "模型端点全部处于熔断状态，且无可用探针")
                return
            i, permit = selected
            base, key, model, effort, attempt = plan[i]
            endpoint = self._plan_key(plan[i])
            emitted = False
            ttft = None
            started_at = self._clock()
            resp = None
            close = None
            permit_resolved = False
            try:
                if cancellation:
                    cancellation.throw_if_cancelled()
                payload = self._build_payload(messages, stream=True)
                payload["model"] = model
                if effort:
                    payload["effort"] = effort
                resp = requests.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json=payload, timeout=120, stream=True,
                )
                close = resp.close
                if cancellation:
                    cancellation.register(close)
                    cancellation.throw_if_cancelled()
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if cancellation:
                        cancellation.throw_if_cancelled()
                    if line and line.startswith(b"data: "):
                        data = line[6:]
                        if data == b"[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk["choices"][0].get("delta", {})
                            if "content" in delta and delta["content"]:
                                if ttft is None:
                                    ttft = self._clock() - started_at
                                emitted = True
                                yield ("chunk", delta["content"])
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue
                self._circuit_registry.record_success(
                    permit,
                    ttft if ttft is not None else self._clock() - started_at,
                )
                permit_resolved = True
                return
            except GeneratorExit:
                self._circuit_registry.record_ignored(permit)
                permit_resolved = True
                raise
            except StreamCancelled:
                self._circuit_registry.record_ignored(permit)
                permit_resolved = True
                raise
            except requests.RequestException as e:
                if cancellation and cancellation.is_cancelled():
                    self._circuit_registry.record_ignored(permit)
                    permit_resolved = True
                    raise StreamCancelled() from e
                disposition = classify_exception(e)
                if disposition == ErrorKind.IGNORED:
                    self._circuit_registry.record_ignored(permit)
                    permit_resolved = True
                    structured_log(
                        "provider_call_ignored", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        reason="non_retryable_stream_error", error=str(e), emitted=emitted,
                    )
                    yield ("error", f"[流式中断: {e}]")
                    return
                if disposition == ErrorKind.AUTH:
                    self._circuit_registry.force_open(permit, reason="auth_or_balance")
                    permit_resolved = True
                    structured_log(
                        "provider_failover", level=logging.WARNING,
                        reason="auth_or_balance", endpoint=endpoint.base_url,
                        model=endpoint.model, error=str(e),
                    )
                    j = self._next_endpoint_index(plan, i)
                else:
                    self._circuit_registry.record_failure(permit, reason=str(e))
                    permit_resolved = True
                    if attempt + 1 < max(1, int(LLM_RETRY_PER_ENDPOINT)):
                        j = i + 1
                    else:
                        j = self._next_endpoint_index(plan, i)

                if emitted:
                    structured_log(
                        "provider_stream_interrupted_after_emit", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        reason="no_retry_after_first_token", error=str(e),
                    )
                    yield ("error", f"[流式中断: {e}]")
                    return
                if j >= len(plan):
                    structured_log(
                        "provider_chain_exhausted", level=logging.ERROR,
                        endpoint=endpoint.base_url, model=endpoint.model, error=str(e),
                    )
                    yield ("error", f"[流式中断: {e}]")
                    return
                nxt = plan[j]
                if self._plan_key(nxt) == endpoint:
                    delay = self._retry_delay(e, nxt[4])
                    structured_log(
                        "provider_retry", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        attempt=nxt[4] + 1, delay_seconds=delay, error=str(e),
                    )
                    if delay > 0:
                        if cancellation:
                            cancellation.throw_if_cancelled()
                        self._sleep(delay)
                else:
                    structured_log(
                        "provider_failover", level=logging.WARNING,
                        reason="transient_exhausted", from_endpoint=endpoint.base_url,
                        from_model=endpoint.model, to_endpoint=self._plan_key(nxt).base_url,
                        to_model=self._plan_key(nxt).model, error=str(e),
                    )
                i = j
                continue
            finally:
                if cancellation and close:
                    try:
                        cancellation.unregister(close)
                    except Exception as cleanup_error:
                        structured_log(
                            "provider_cleanup_error", level=logging.WARNING,
                            endpoint=endpoint.base_url, model=endpoint.model,
                            stage="unregister", error=str(cleanup_error),
                        )
                if resp is not None:
                    try:
                        resp.close()
                    except Exception as cleanup_error:
                        structured_log(
                            "provider_cleanup_error", level=logging.WARNING,
                            endpoint=endpoint.base_url, model=endpoint.model,
                            stage="close", error=str(cleanup_error),
                        )
                if not permit_resolved:
                    self._circuit_registry.record_failure(
                        permit, reason="unhandled_stream_exception",
                    )

    def _llm_endpoints(self) -> list:
        """Respect dedicated endpoints, with global fallback only when opted in."""
        if self.use_configured_slot:
            conf = SMALL_MODEL if self.slot == "small" else TEXT_MODEL
            if conf.base_url and conf.api_key and conf.model:
                chain = [(conf.base_url.rstrip("/"), conf.api_key,
                          conf.model, conf.effort or None)]
            else:
                chain = [(self.base_url, self.api_key, self.model, None)]
                if MIMO_MODEL_BACKUP and MIMO_MODEL_BACKUP != self.model:
                    chain.append((self.base_url, self.api_key, MIMO_MODEL_BACKUP, None))
        else:
            chain = [(self.base_url, self.api_key, self.model, None)]
        if (self.allow_fallback and FALLBACK_LLM_BASE_URL
                and FALLBACK_LLM_API_KEY and FALLBACK_LLM_MODEL):
            fallback = (FALLBACK_LLM_BASE_URL.rstrip("/"), FALLBACK_LLM_API_KEY,
                        FALLBACK_LLM_MODEL, FALLBACK_LLM_EFFORT or None)
            if (fallback[0], fallback[2]) != (chain[0][0], chain[0][2]):
                chain.append(fallback)
        return chain

    def _attempt_plan(self) -> list:
        """把「端点 x 每端点重试次数」摊平成一张顺序清单，便于单层循环控制。"""
        attempts = max(1, int(LLM_RETRY_PER_ENDPOINT))
        plan = []
        for base, key, model, effort in self._llm_endpoints():
            for attempt in range(attempts):
                plan.append((base, key, model, effort, attempt))
        return plan

    @staticmethod
    def _plan_key(entry) -> EndpointKey:
        return EndpointKey(entry[0], entry[2])

    def _acquire_permitted_attempt(self, plan: list, start: int):
        """Acquire the first permitted candidate, or one all-OPEN forced probe."""
        seen: set[EndpointKey] = set()
        candidates: list[EndpointKey] = []
        first_index: dict[EndpointKey, int] = {}
        for index in range(start, len(plan)):
            key = self._plan_key(plan[index])
            if key in seen:
                continue
            seen.add(key)
            candidates.append(key)
            first_index[key] = index
            permit = self._circuit_registry.acquire(key)
            if permit is not None:
                if index != start:
                    structured_log(
                        "provider_failover",
                        reason="circuit_open_or_unavailable",
                        from_endpoint=self._plan_key(plan[start]).base_url,
                        from_model=self._plan_key(plan[start]).model,
                        to_endpoint=key.base_url,
                        to_model=key.model,
                    )
                return index, permit

        forced_permit = self._circuit_registry.forced_probe(candidates)
        if forced_permit is None or forced_permit.key is None:
            return None
        selected = first_index[forced_permit.key]
        structured_log(
            "provider_failover",
            level=logging.WARNING,
            reason="all_candidates_open_forced_probe",
            from_endpoint=self._plan_key(plan[start]).base_url,
            from_model=self._plan_key(plan[start]).model,
            to_endpoint=forced_permit.key.base_url,
            to_model=forced_permit.key.model,
        )
        return selected, forced_permit

    def _next_endpoint_index(self, plan: list, current: int) -> int:
        current_key = self._plan_key(plan[current])
        index = current + 1
        while index < len(plan) and self._plan_key(plan[index]) == current_key:
            index += 1
        return index

    def _retry_delay(self, exc, next_attempt: int) -> float:
        return calculate_backoff(
            next_attempt,
            base_seconds=LLM_RETRY_BACKOFF_SECONDS,
            max_seconds=LLM_RETRY_BACKOFF_MAX_SECONDS,
            retry_after=retry_after_seconds(exc),
            jitter=LLM_RETRY_JITTER,
        )

    def _call_llm(self, messages: list,
                  cancellation: CancellationToken = None,
                  required_tool: bool = False) -> dict:
        """非流式调用 LLM：端点级放行 -> 重试 -> 备用模型 -> 跨供应商降级。"""
        plan = self._attempt_plan()
        last_err = None
        i = 0
        while i < len(plan):
            selected = self._acquire_permitted_attempt(plan, i)
            if selected is None:
                structured_log(
                    "provider_chain_unavailable", level=logging.ERROR,
                    reason="all_candidates_open", attempts=len(plan),
                )
                break
            i, permit = selected
            base, key, model, effort, attempt = plan[i]
            endpoint = self._plan_key(plan[i])
            resp = None
            close = None
            started_at = self._clock()
            permit_resolved = False
            try:
                if cancellation:
                    cancellation.throw_if_cancelled()
                payload = self._build_payload(
                    messages, stream=False, required_tool=required_tool,
                )
                payload["model"] = model
                if effort:
                    payload["effort"] = effort
                resp = requests.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json=payload, timeout=90,
                )
                close = resp.close
                if cancellation:
                    cancellation.register(close)
                    cancellation.throw_if_cancelled()
                resp.raise_for_status()
                message = resp.json()["choices"][0]["message"]
                self._circuit_registry.record_success(
                    permit, self._clock() - started_at,
                )
                permit_resolved = True
                return message
            except StreamCancelled:
                self._circuit_registry.record_ignored(permit)
                permit_resolved = True
                raise
            except requests.RequestException as e:
                last_err = e
                if cancellation and cancellation.is_cancelled():
                    self._circuit_registry.record_ignored(permit)
                    permit_resolved = True
                    raise StreamCancelled() from e
                disposition = classify_exception(e)
                if disposition == ErrorKind.IGNORED:
                    self._circuit_registry.record_ignored(permit)
                    permit_resolved = True
                    structured_log(
                        "provider_call_ignored", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        reason="non_retryable_error", error=str(e),
                    )
                    return {"content": f"调用失败: {e}"}
                if disposition == ErrorKind.AUTH:
                    self._circuit_registry.force_open(permit, reason="auth_or_balance")
                    permit_resolved = True
                    structured_log(
                        "provider_failover", level=logging.WARNING,
                        reason="auth_or_balance", endpoint=endpoint.base_url,
                        model=endpoint.model, error=str(e),
                    )
                    j = self._next_endpoint_index(plan, i)
                else:
                    self._circuit_registry.record_failure(permit, reason=str(e))
                    permit_resolved = True
                    if attempt + 1 < max(1, int(LLM_RETRY_PER_ENDPOINT)):
                        j = i + 1
                    else:
                        j = self._next_endpoint_index(plan, i)

                if j >= len(plan):
                    structured_log(
                        "provider_chain_exhausted", level=logging.ERROR,
                        endpoint=endpoint.base_url, model=endpoint.model, error=str(e),
                    )
                    return {"content": f"调用失败: {e}"}
                nxt = plan[j]
                if self._plan_key(nxt) == endpoint:
                    delay = self._retry_delay(e, nxt[4])
                    structured_log(
                        "provider_retry", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        attempt=nxt[4] + 1, delay_seconds=delay, error=str(e),
                    )
                    if delay > 0:
                        if cancellation:
                            cancellation.throw_if_cancelled()
                        self._sleep(delay)
                else:
                    structured_log(
                        "provider_failover", level=logging.WARNING,
                        reason="transient_exhausted", from_endpoint=endpoint.base_url,
                        from_model=endpoint.model, to_endpoint=self._plan_key(nxt).base_url,
                        to_model=self._plan_key(nxt).model, error=str(e),
                    )
                i = j
                continue
            finally:
                if cancellation and close:
                    try:
                        cancellation.unregister(close)
                    except Exception as cleanup_error:
                        structured_log(
                            "provider_cleanup_error", level=logging.WARNING,
                            endpoint=endpoint.base_url, model=endpoint.model,
                            stage="unregister", error=str(cleanup_error),
                        )
                if resp is not None:
                    try:
                        resp.close()
                    except Exception as cleanup_error:
                        structured_log(
                            "provider_cleanup_error", level=logging.WARNING,
                            endpoint=endpoint.base_url, model=endpoint.model,
                            stage="close", error=str(cleanup_error),
                        )
                if not permit_resolved:
                    self._circuit_registry.record_failure(
                        permit, reason="unhandled_exception",
                    )
        return {"content": f"调用失败: {last_err}"}
    def _call_llm_stream(self, messages: list,
                         cancellation: CancellationToken = None) -> Generator[str, None, None]:
        """流式调用 LLM，逐 token yield。"""
        payload = self._build_payload(messages, stream=True)
        if cancellation:
            cancellation.throw_if_cancelled()
        resp = None
        close = None
        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=payload, timeout=120, stream=True,
            )
            close = resp.close
            if cancellation:
                cancellation.register(close)
                cancellation.throw_if_cancelled()
            resp.raise_for_status()
            for line in resp.iter_lines():
                if cancellation:
                    cancellation.throw_if_cancelled()
                if line and line.startswith(b"data: "):
                    data = line[6:]
                    if data == b"[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            yield delta["content"]
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
        except StreamCancelled:
            raise
        except requests.RequestException as e:
            if cancellation and cancellation.is_cancelled():
                raise StreamCancelled() from e
            print(f"[ERROR] {self.name} 流式调用失败: {e}")
            yield f"\n[流式中断: {e}]"

        finally:
            if cancellation and close:
                cancellation.unregister(close)
            if resp is not None:
                resp.close()

    def _build_payload(self, messages: list, stream: bool,
                        required_tool: bool = False) -> dict:
        payload_messages = list(messages or [])
        has_same_system = any(
            isinstance(message, dict)
            and message.get("role") == "system"
            and message.get("content") == self.system_prompt
            for message in payload_messages
        )
        if self.system_prompt and not has_same_system:
            payload_messages = (
                [{"role": "system", "content": self.system_prompt}]
                + payload_messages
            )
        payload = {
            "model": self.model,
            "messages": payload_messages,
            "temperature": self.temperature,
        }
        if stream:
            payload["stream"] = True
        if self.tools:
            payload["tools"] = [t.to_openai_spec() for t in self.tools]
            payload["tool_choice"] = "required" if required_tool else self.tool_choice
        return payload
