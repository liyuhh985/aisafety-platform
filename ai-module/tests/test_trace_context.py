"""全链路 TraceId 上下文与 FastAPI 透传单元测试。"""
import asyncio
import logging

from fastapi.testclient import TestClient

import server
from core.trace import (
    TRACE_ID_HEADER,
    TraceLogFilter,
    get_trace_id,
    reset_trace_id,
    sanitize_trace_id,
    set_trace_id,
)


def test_sanitize_trace_id_guards_against_log_injection():
    assert sanitize_trace_id("trace-abc_01") == "trace-abc_01"
    bad = sanitize_trace_id("bad\r\nforged")
    assert "\n" not in bad and len(bad) == 16
    assert len(sanitize_trace_id("")) == 16


def test_contextvar_isolates_concurrent_coroutines():
    async def worker(tid: str) -> tuple[str, str]:
        tok = set_trace_id(tid)
        try:
            await asyncio.sleep(0.01)
            rec = logging.LogRecord("safety.ai", logging.INFO, "", 1, "msg", (), None)
            TraceLogFilter().filter(rec)
            return get_trace_id(), rec.trace_id
        finally:
            reset_trace_id(tok)

    async def runner():
        return await asyncio.gather(worker("req-A"), worker("req-B"), worker("req-C"))

    res = asyncio.run(runner())
    assert res == [("req-A", "req-A"), ("req-B", "req-B"), ("req-C", "req-C")]
    assert get_trace_id() == "-"


def test_server_echoes_trace_header_on_health_and_401():
    client = TestClient(server.app)

    r_ok = client.get("/api/ai/health", headers={TRACE_ID_HEADER: "java-trace-888"})
    assert r_ok.status_code == 200
    assert r_ok.headers.get(TRACE_ID_HEADER) == "java-trace-888"

    # 即便最内层鉴权返回 401，最外层中间件也必须回传 traceId 方便排障
    r_401 = client.post("/api/ai/analyze", headers={TRACE_ID_HEADER: "java-trace-401"})
    assert r_401.status_code == 401
    assert r_401.headers.get(TRACE_ID_HEADER) == "java-trace-401"


def test_with_trace_keeps_trace_inside_streaming_generator():
    async def fake_gen():
        yield get_trace_id()
        await asyncio.sleep(0)
        yield get_trace_id()

    async def collect():
        return [item async for item in server._with_trace("stream-trace-99", fake_gen())]

    items = asyncio.run(collect())
    assert items == ["stream-trace-99", "stream-trace-99"]
    assert get_trace_id() == "-"

def test_trace_context_restores_previous_value():
    outer = set_trace_id("outer-trace")
    try:
        from core.trace import trace_context
        with trace_context("inner-trace"):
            assert get_trace_id() == "inner-trace"
        assert get_trace_id() == "outer-trace"
    finally:
        reset_trace_id(outer)


def test_child_logger_record_has_trace_id_without_parent_filter():
    logger = logging.getLogger("safety.ai.hazard_queue")
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = Capture()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    tok = set_trace_id("child-trace-1")
    try:
        logger.info("queue event")
    finally:
        reset_trace_id(tok)
        logger.removeHandler(handler)

    assert records[-1].trace_id == "child-trace-1"


def test_install_trace_logging_formatter_emits_trace_id():
    import io
    from core.trace import install_trace_logging

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(trace_id)s %(message)s"))
    logger = logging.getLogger("core.assistant_graph")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        install_trace_logging()
        tok = set_trace_id("fmt-trace-1")
        try:
            logger.warning("planner failed")
        finally:
            reset_trace_id(tok)
    finally:
        logger.removeHandler(handler)
        logger.propagate = True

    assert "trace_id=fmt-trace-1" in stream.getvalue()

def test_submit_with_context_propagates_to_thread_pool():
    from concurrent.futures import ThreadPoolExecutor
    from core.trace import submit_with_context

    tok = set_trace_id("pool-trace-1")
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert submit_with_context(pool, get_trace_id).result(timeout=2) == "pool-trace-1"
    finally:
        reset_trace_id(tok)

