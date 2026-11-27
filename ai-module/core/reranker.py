# -*- coding: utf-8 -*-
"""Reranker interface and safe fallback wrapper for retrieval experiments."""

from typing import Protocol

from config import RERANK_TIMEOUT_SECONDS
from core.cancellation import StreamCancelled


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[dict], final_k: int,
               cancellation=None, timeout_seconds: float = RERANK_TIMEOUT_SECONDS) -> list[dict]:
        """Return candidates in reranked order."""
        ...


class NoopReranker:
    def rerank(self, query: str, candidates: list[dict], final_k: int,
               cancellation=None, timeout_seconds: float = RERANK_TIMEOUT_SECONDS) -> list[dict]:
        return list(candidates[:max(0, int(final_k))])


def _candidate_ids(candidates: list[dict]) -> list:
    return [item.get("id") for item in candidates if isinstance(item, dict)]


def safe_rerank(reranker, query: str, candidates: list[dict], final_k: int,
                cancellation=None, timeout_seconds: float = RERANK_TIMEOUT_SECONDS) -> list[dict]:
    """Run a reranker, validating output and falling back to original order."""
    candidates = list(candidates or [])
    final_k = max(0, int(final_k))
    if not candidates or final_k == 0:
        return []

    try:
        ranked = reranker.rerank(
            query,
            candidates,
            final_k,
            cancellation=cancellation,
            timeout_seconds=timeout_seconds,
        )
    except StreamCancelled:
        raise
    except Exception:
        return candidates[:final_k]

    if not isinstance(ranked, list) or any(not isinstance(item, dict) for item in ranked):
        return candidates[:final_k]

    original_ids = _candidate_ids(candidates)
    ranked_ids = _candidate_ids(ranked)
    original_set = set(original_ids)

    if (not ranked_ids or len(ranked_ids) != len(set(ranked_ids))
            or any(item_id not in original_set for item_id in ranked_ids)):
        return candidates[:final_k]

    selected = list(ranked[:final_k])
    selected_ids = [item.get("id") for item in selected]
    for item in candidates:
        if len(selected) >= final_k:
            break
        if item.get("id") not in selected_ids:
            selected.append(item)
            selected_ids.append(item.get("id"))
    return selected
