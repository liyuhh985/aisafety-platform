"""
视觉模型客户端 — 自封装，无 LangChain 依赖。
OpenAI-compatible API 格式，支持多供应商切换。

供应商优先级（由 VISION_PROVIDER 指定）：
  opendesign  OpenDesign Go  DeepSeek V4.1 Flash（默认）
  mimo        MiMo           mimo-v2.6-flash

结果缓存（VISION_CACHE=1，默认开启）：
  同一张图 + 同一提示词 + 同一模型 → 只请求一次，之后读磁盘缓存。
  OpenDesign 按请求次数计费，缓存能让重跑成本归零，且不影响结果正确性。
  需要强制重算时设 VISION_CACHE=0 或删掉 .cache 目录。
"""
import base64
import hashlib
import json
import logging
import os
import time
from io import BytesIO
from typing import Callable, Optional, Sequence

import requests
from PIL import Image

from config import (
    MAX_IMAGE_SIZE,
    VISION_PROVIDER,
    VISION_CACHE, VISION_CACHE_DIR,
    VISION_MODEL,
    VISION_FALLBACK_PROVIDERS,
    VISION_RETRY_PER_PROVIDER,
    VISION_RETRY_BACKOFF_SECONDS,
    LLM_RETRY_BACKOFF_MAX_SECONDS,
    LLM_RETRY_JITTER,
    OPENDESIGN_BASE_URL, OPENDESIGN_API_KEY, OPENDESIGN_VISION_MODEL,
    MIMO_BASE_URL, MIMO_API_KEY, MIMO_VISION_MODEL,
)
from core.provider_resilience import (
    CircuitBreakerRegistry,
    CircuitPermit,
    EndpointKey,
    ErrorKind,
    calculate_backoff,
    classify_exception,
    get_circuit_breaker_registry,
    retry_after_seconds,
    structured_log,
)

# 供应商注册表
_PROVIDERS = {
    "opendesign": {
        "base_url": OPENDESIGN_BASE_URL,
        "api_key": OPENDESIGN_API_KEY,
        "model": OPENDESIGN_VISION_MODEL,
    },
    "mimo": {
        "base_url": MIMO_BASE_URL,
        "api_key": MIMO_API_KEY,
        "model": MIMO_VISION_MODEL,
    },
    # 统一槽位：视觉配置来自 LLM_VISION_*（默认 DeepSeek）
    "deepseek": {
        "base_url": VISION_MODEL.base_url,
        "api_key": VISION_MODEL.api_key,
        "model": VISION_MODEL.model,
        "max_tokens": VISION_MODEL.max_tokens,
    },
}


# ---------------------------------------------------------------- 缓存
def _file_sha1(path: str) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _cache_file(img_sha: str, prompt: str, model: str) -> str:
    pk = hashlib.sha1(prompt.encode("utf-8")).hexdigest()[:16]
    mk = hashlib.sha1(model.encode("utf-8")).hexdigest()[:8]
    d = os.path.join(VISION_CACHE_DIR, mk)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{img_sha}_{pk}.json")


def cache_stats() -> tuple:
    n = size = 0
    if os.path.isdir(VISION_CACHE_DIR):
        for root, _, files in os.walk(VISION_CACHE_DIR):
            for f in files:
                if f.endswith(".json"):
                    n += 1
                    size += os.path.getsize(os.path.join(root, f))
    return n, size


class VisionClient:
    """视觉模型客户端，支持图片识别、结构化 JSON 和多供应商 Failover。"""

    def __init__(
        self,
        provider: str = None,
        fallback_providers: Sequence[str] | str | None = None,
        *,
        circuit_registry: CircuitBreakerRegistry | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        name = (provider or VISION_PROVIDER or "deepseek").strip().lower()
        primary = self._provider_spec(name, strict=True)
        self.provider = name
        self.base_url = primary["base_url"]
        self.api_key = primary["api_key"]
        self.model = primary["model"]
        self.max_tokens = primary.get("max_tokens")

        if fallback_providers is None:
            fallback_names = list(VISION_FALLBACK_PROVIDERS)
        elif isinstance(fallback_providers, str):
            fallback_names = [part.strip() for part in fallback_providers.split(",") if part.strip()]
        else:
            fallback_names = [str(part).strip() for part in fallback_providers if str(part).strip()]
        self.providers = self._build_provider_chain(name, fallback_names)
        self.fallback_providers = tuple(spec["name"] for spec in self.providers[1:])
        self._circuit_registry = circuit_registry or get_circuit_breaker_registry()
        self._clock = clock
        self._sleep = sleep_fn

    @staticmethod
    def _provider_spec(name: str, *, strict: bool) -> dict | None:
        name = (name or "").strip().lower()
        if name not in _PROVIDERS:
            raise ValueError(f"未知的视觉供应商: {name}；可选 {list(_PROVIDERS)}")
        conf = _PROVIDERS[name]
        base_url = (conf.get("base_url") or "").strip().rstrip("/")
        api_key = (conf.get("api_key") or "").strip()
        model = (conf.get("model") or "").strip()
        if not api_key or not base_url or not model:
            if strict:
                missing = "API Key" if not api_key else ("base_url" if not base_url else "model")
                raise ValueError(f"供应商 {name} 缺少 {missing}，请检查 .env")
            return None
        return {
            "name": name,
            "base_url": base_url,
            "api_key": api_key,
            "model": model,
            "max_tokens": conf.get("max_tokens"),
        }

    def _build_provider_chain(self, primary_name: str, fallback_names: Sequence[str]) -> list[dict]:
        chain: list[dict] = []
        seen: set[str] = set()
        for candidate in [primary_name, *fallback_names]:
            name = (candidate or "").strip().lower()
            if not name or name in seen:
                continue
            spec = self._provider_spec(name, strict=(name == primary_name))
            if spec is None:
                print(f"[WARN] 视觉备用供应商 {name} 缺少凭据，已跳过")
                continue
            seen.add(name)
            chain.append(spec)
        return chain

    @staticmethod
    def _endpoint_key(spec: dict) -> EndpointKey:
        return EndpointKey(spec["base_url"], spec["model"])

    @staticmethod
    def _build_payload(spec: dict, prompt: str, image_b64: str, temperature: float) -> dict:
        payload = {
            "model": spec["model"],
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url",
                     "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                ],
            }],
            "temperature": temperature,
        }
        if spec.get("max_tokens"):
            payload["max_tokens"] = spec["max_tokens"]
        return payload

    @staticmethod
    def _read_cache(cache_file: str | None) -> str | None:
        if not cache_file or not os.path.isfile(cache_file):
            return None
        try:
            with open(cache_file, encoding="utf-8") as handle:
                return json.load(handle).get("content")
        except Exception:
            return None

    @staticmethod
    def _write_cache(cache_file: str | None, content: str, model: str, usage) -> None:
        if not cache_file:
            return
        try:
            with open(cache_file, "w", encoding="utf-8") as handle:
                json.dump({"content": content, "model": model, "usage": usage},
                          handle, ensure_ascii=False)
        except Exception:
            pass

    def analyze(self, image_path: str, prompt: str, temperature: float = 0.3) -> Optional[str]:
        """发送图片 + 提示词，按主备供应商链返回模型回复文本。

        瞬时错误先在同一供应商内 Jitter 退避重试；鉴权/余额/瞬时重试耗尽后
        切下一个供应商。400/422 等业务错误不重试、不放大请求量。
        所有供应商都失败时抛出最后一个请求异常；缓存命中仍直接返回。
        """
        img_sha = None
        cache_files: dict[str, str | None] = {spec["name"]: None for spec in self.providers}
        if VISION_CACHE:
            try:
                img_sha = _file_sha1(image_path)
                for spec in self.providers:
                    cache_file = _cache_file(img_sha, prompt, spec["model"])
                    cache_files[spec["name"]] = cache_file
                    cached = self._read_cache(cache_file)
                    if cached is not None:
                        return cached
            except Exception:
                img_sha = None

        image_b64 = self._encode_image(image_path)
        if image_b64 is None:
            return None

        max_attempts = max(1, int(VISION_RETRY_PER_PROVIDER))
        last_error = None
        permitted_any = False
        for index, spec in enumerate(self.providers):
            endpoint = self._endpoint_key(spec)
            permit = self._circuit_registry.acquire(endpoint)
            if permit is None:
                structured_log(
                    "provider_failover", level=logging.WARNING,
                    reason="circuit_open", endpoint=endpoint.base_url, model=endpoint.model,
                )
                continue
            permitted_any = True
            status, content, error = self._call_provider(
                permit, spec, image_b64, prompt, temperature,
                cache_files.get(spec["name"]), max_attempts=max_attempts,
            )
            if status == "success":
                return content
            if status == "ignored":
                return None
            if error is not None:
                last_error = error
            if index + 1 < len(self.providers) and error is not None:
                next_spec = self.providers[index + 1]
                structured_log(
                    "provider_failover", level=logging.WARNING,
                    reason="provider_unavailable", from_endpoint=endpoint.base_url,
                    from_model=endpoint.model, to_endpoint=next_spec["base_url"],
                    to_model=next_spec["model"], error=str(error),
                )

        if not permitted_any:
            forced_permit = self._circuit_registry.forced_probe(
                [self._endpoint_key(spec) for spec in self.providers]
            )
            if forced_permit is not None and forced_permit.key is not None:
                spec = next(
                    (item for item in self.providers
                     if self._endpoint_key(item) == forced_permit.key),
                    None,
                )
                if spec is not None:
                    status, content, error = self._call_provider(
                        forced_permit, spec, image_b64, prompt, temperature,
                        cache_files.get(spec["name"]), max_attempts=1,
                    )
                    if status == "success":
                        return content
                    if status == "ignored":
                        return None
                    if error is not None:
                        last_error = error

        if last_error is not None:
            raise last_error
        raise RuntimeError("视觉供应商全部不可用")

    def _call_provider(
        self,
        permit: CircuitPermit,
        spec: dict,
        image_b64: str,
        prompt: str,
        temperature: float,
        cache_file: str | None,
        *,
        max_attempts: int,
    ) -> tuple[str, str | None, Exception | None]:
        endpoint = self._endpoint_key(spec)
        try:
            payload = self._build_payload(spec, prompt, image_b64, temperature)
        except BaseException:
            self._circuit_registry.record_failure(permit, reason="payload_build_error")
            raise
        last_error = None
        current_permit = permit
        for attempt in range(max_attempts):
            if current_permit is None:
                current_permit = self._circuit_registry.acquire(endpoint)
                if current_permit is None:
                    return "skipped", None, last_error
            resp = None
            started_at = self._clock()
            permit_resolved = False
            try:
                resp = requests.post(
                    f"{spec['base_url']}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {spec['api_key']}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=120,
                )
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                self._circuit_registry.record_success(current_permit, self._clock() - started_at)
                permit_resolved = True
                self._write_cache(cache_file, content, spec["model"], data.get("usage"))
                return "success", content, None
            except (KeyError, IndexError, TypeError, ValueError) as e:
                last_error = e
                self._circuit_registry.record_failure(
                    current_permit, reason="invalid_provider_response",
                )
                permit_resolved = True
                structured_log(
                    "provider_call_ignored", level=logging.WARNING,
                    endpoint=endpoint.base_url, model=endpoint.model,
                    reason="invalid_provider_response", error=str(e),
                )
                return "failed", None, e
            except requests.RequestException as e:
                last_error = e
                disposition = classify_exception(e)
                if isinstance(e, requests.HTTPError) and e.response is not None:
                    body = getattr(e.response, "text", "")[:500]
                    print(f"[ERROR] API 请求失败: {e}")
                    print(f"[ERROR] 响应体: {body}")
                if disposition == ErrorKind.IGNORED:
                    self._circuit_registry.record_ignored(current_permit)
                    permit_resolved = True
                    structured_log(
                        "provider_call_ignored", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model,
                        reason="non_retryable_error", error=str(e),
                    )
                    return "ignored", None, e
                if disposition == ErrorKind.AUTH:
                    self._circuit_registry.force_open(current_permit, reason="auth_or_balance")
                    permit_resolved = True
                    structured_log(
                        "provider_failover", level=logging.WARNING,
                        reason="auth_or_balance", endpoint=endpoint.base_url,
                        model=endpoint.model, error=str(e),
                    )
                    return "failed", None, e

                self._circuit_registry.record_failure(current_permit, reason=str(e))
                permit_resolved = True
                if attempt + 1 >= max_attempts:
                    structured_log(
                        "provider_retry_exhausted", level=logging.WARNING,
                        endpoint=endpoint.base_url, model=endpoint.model, error=str(e),
                    )
                    return "failed", None, e
                delay = calculate_backoff(
                    attempt + 1,
                    base_seconds=VISION_RETRY_BACKOFF_SECONDS,
                    max_seconds=LLM_RETRY_BACKOFF_MAX_SECONDS,
                    retry_after=retry_after_seconds(e),
                    jitter=LLM_RETRY_JITTER,
                )
                structured_log(
                    "provider_retry", level=logging.WARNING,
                    endpoint=endpoint.base_url, model=endpoint.model,
                    attempt=attempt + 2, delay_seconds=delay, error=str(e),
                )
                if delay > 0:
                    self._sleep(delay)
                current_permit = None
            finally:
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
                        current_permit, reason="unhandled_exception",
                    )
        return "failed", None, last_error
    def analyze_json(self, image_path: str, prompt: str,
                     temperature: float = 0.3) -> Optional[dict]:
        """识图并以 JSON 格式返回。自动清理 markdown 代码块包裹。"""
        text = self.analyze(image_path, prompt, temperature)
        if text is None:
            return None
        return self._extract_json(text)

    def _encode_image(self, image_path: str) -> Optional[str]:
        """加载图片、缩放后转 base64。"""
        try:
            img = Image.open(image_path)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            if img.width > MAX_IMAGE_SIZE[0] or img.height > MAX_IMAGE_SIZE[1]:
                img.thumbnail(MAX_IMAGE_SIZE, Image.LANCZOS)

            buf = BytesIO()
            img.save(buf, format="JPEG", quality=85)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception as e:
            print(f"[ERROR] 图片编码失败: {e}")
            return None

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """从模型回复中提取 JSON，兼容 markdown 代码块包裹与含未转义引号的情况。"""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:]) if len(lines) > 1 else text
            if text.rstrip().endswith("```"):
                text = text.rstrip()[:-3].strip()

        # 优先剥掉 markdown 后再整体解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            print(f"[WARN] JSON 解析失败，原始回复:\n{text[:500]}")
            return None

        block = text[start:end + 1]
        try:
            return json.loads(block)
        except json.JSONDecodeError:
            pass

        # 修复字符串值内的裸双引号
        try:
            from json_repair import repair_json
            fixed = repair_json(block)
            if fixed is not None:
                return fixed
        except Exception:
            pass

        print(f"[WARN] JSON 解析失败，原始回复:\n{text[:500]}")
        return None


# 兼容旧名字（项目内多处 import 的是 MiMoVisionClient）
MiMoVisionClient = VisionClient

# 单例（延迟创建，避免导入时因缺 key 直接崩）
_client = None


def get_client(provider: str = None) -> VisionClient:
    global _client
    if _client is None or provider:
        _client = VisionClient(provider)
    return _client


class _LazyClient:
    """模块级 client，首次使用时才真正初始化"""

    def __getattr__(self, name):
        return getattr(get_client(), name)


client = _LazyClient()
