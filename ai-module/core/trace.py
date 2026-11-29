"""跨协程/跨线程全链路 TraceId 上下文与日志染色工具。

ContextVar 不会自动穿透 ``run_in_executor`` 或普通 ``ThreadPoolExecutor.submit``，
因此生产线程必须使用本模块的 ``wrap_callable`` / ``submit_with_context``。
"""
from __future__ import annotations

import contextvars
import functools
import logging
import re
import sys
import uuid
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Any, Callable, Iterator, TypeVar

TRACE_ID_HEADER = "X-Trace-Id"
_SAFE_TRACE_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_TRACE_ID_VAR: ContextVar[str] = ContextVar("trace_id", default="-")
_F = TypeVar("_F", bound=Callable[..., Any])


def sanitize_trace_id(raw: str | None) -> str:
    """校验上游传入的 X-Trace-Id，防换行控制符日志注入；非法或缺失时生成 16 位短 UUID。"""
    if raw:
        candidate = raw.strip()
        if _SAFE_TRACE_RE.match(candidate):
            return candidate
    return uuid.uuid4().hex[:16]


def current_or_generated_trace_id() -> str:
    """返回当前 TraceId；尚未绑定上下文时生成一个新的合法值。"""
    trace_id = get_trace_id()
    if trace_id and trace_id != "-":
        return trace_id
    return sanitize_trace_id(None)


def get_trace_id() -> str:
    """获取当前协程或线程绑定的 trace_id。"""
    return _TRACE_ID_VAR.get()


def set_trace_id(trace_id: str) -> Token[str]:
    """设置当前上下文 trace_id 并返回恢复用 Token。"""
    return _TRACE_ID_VAR.set(trace_id)


def reset_trace_id(token: Token[str]) -> None:
    """恢复上下文到调用前状态（务必放在 finally 中执行）。"""
    _TRACE_ID_VAR.reset(token)


@contextmanager
def trace_context(raw_trace_id: str | None) -> Iterator[str]:
    """临时绑定 TraceId，并在退出时恢复外层上下文。"""
    trace_id = sanitize_trace_id(raw_trace_id)
    token = set_trace_id(trace_id)
    try:
        yield trace_id
    finally:
        reset_trace_id(token)


def wrap_callable(fn: _F) -> _F:
    """捕获调用方 ContextVar 快照，返回可在任意线程安全执行的包装函数。"""
    captured = contextvars.copy_context()

    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        return captured.run(fn, *args, **kwargs)

    return wrapped  # type: ignore[return-value]


def submit_with_context(executor, fn: _F, *args, **kwargs):
    """向线程池提交任务时复制调用方上下文。"""
    return executor.submit(wrap_callable(fn), *args, **kwargs)


class TraceLogFilter(logging.Filter):
    """自动向每条 LogRecord 注入 trace_id 字段。"""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "trace_id"):
            record.trace_id = get_trace_id()
        return True


class TraceIdFormatter(logging.Formatter):
    """保留原 Formatter 输出，并在行首增加统一 trace_id 标记。"""

    def __init__(self, wrapped: logging.Formatter | None = None):
        super().__init__()
        self._wrapped = wrapped or logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "trace_id"):
            record.trace_id = get_trace_id()
        rendered = self._wrapped.format(record)
        prefix = f"[trace_id={record.trace_id}]"
        return rendered if rendered.startswith(prefix) else f"{prefix} {rendered}"


_RECORD_FACTORY_LOCK = False


def _install_log_record_factory() -> None:
    """全局注入 trace_id，确保任意业务子 Logger 的 Formatter 都能引用该字段。"""
    global _RECORD_FACTORY_LOCK
    if _RECORD_FACTORY_LOCK:
        return
    previous_factory = logging.getLogRecordFactory()

    def factory(*args, **kwargs):
        record = previous_factory(*args, **kwargs)
        record.trace_id = get_trace_id()
        return record

    factory._safety_trace_factory = True  # type: ignore[attr-defined]
    logging.setLogRecordFactory(factory)
    _RECORD_FACTORY_LOCK = True


def _iter_loggers() -> Iterator[logging.Logger]:
    yield logging.getLogger()
    for candidate in list(logging.root.manager.loggerDict.values()):
        if isinstance(candidate, logging.Logger):
            yield candidate


def _ensure_trace_handler(handler: logging.Handler) -> None:
    if not any(isinstance(flt, TraceLogFilter) for flt in handler.filters):
        handler.addFilter(TraceLogFilter())
    if not isinstance(handler.formatter, TraceIdFormatter):
        handler.setFormatter(TraceIdFormatter(handler.formatter))


def install_trace_logging(target_logger: logging.Logger | None = None) -> None:
    """幂等安装全局 Trace 日志能力。

    ``target_logger`` 仅为兼容旧调用保留，实际会对 root 与所有现存 Handler 生效；
    FastAPI/uvicorn 或 basicConfig 后续新增 Handler 时，应在启动生命周期内再次调用。
    """
    del target_logger
    _install_log_record_factory()

    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        root.addHandler(handler)
    if root.level == logging.WARNING or root.level == logging.NOTSET:
        root.setLevel(logging.INFO)

    for log in _iter_loggers():
        for handler in list(log.handlers):
            _ensure_trace_handler(handler)
