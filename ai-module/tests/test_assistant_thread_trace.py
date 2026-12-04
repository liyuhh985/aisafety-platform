"""生产线程池必须复制调用方 ContextVar。"""
import asyncio

import server
import core.assistant_graph as ag
from core.trace import get_trace_id, reset_trace_id, set_trace_id


def test_run_blocking_preserves_contextvar():
    async def scenario():
        token = set_trace_id("img-trace-1")
        try:
            return await server._run_blocking(get_trace_id)
        finally:
            reset_trace_id(token)

    assert asyncio.run(scenario()) == "img-trace-1"


def test_candidate_probe_threads_preserve_context(monkeypatch):
    token = set_trace_id("probe-trace-1")
    try:
        monkeypatch.setattr(ag, "PROBE_TOP1_SCORE", True)
        monkeypatch.setattr(ag, "_pending_probes", lambda state: [
            ("fire", "case", "q1", "tb_hazard_case"),
            ("traffic", "case", "q2", "tb_hazard_case"),
        ])
        monkeypatch.setattr(ag, "_probe_top1_score", lambda *args, **kwargs: get_trace_id())

        assert ag._collect_retrieval_scores({}) == {
            "fire": {"case": "probe-trace-1"},
            "traffic": {"case": "probe-trace-1"},
        }
    finally:
        reset_trace_id(token)


def test_task_draft_thread_preserves_context(monkeypatch):
    token = set_trace_id("draft-trace-1")
    try:
        monkeypatch.setattr(
            ag,
            "build_task_draft",
            lambda state, cancellation=None: get_trace_id(),
        )
        future = ag._submit_task_draft({}, None)
        assert future.result(timeout=2) == "draft-trace-1"
    finally:
        reset_trace_id(token)
