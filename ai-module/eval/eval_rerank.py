# -*- coding: utf-8 -*-
"""Read-only comparison of baseline, expanded candidates, and reranking."""

import json
import os
import sys
import time
from pathlib import Path

_HERE = os.path.dirname(os.path.abspath(__file__))
_AI_ROOT = os.path.dirname(_HERE)
for _p in (_HERE, _AI_ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from config import (
    RERANK_API_KEY,
    RERANK_BASE_URL,
    RERANK_CANDIDATE_K,
    RERANK_ENABLED,
    RERANK_FINAL_K,
    RERANK_MODEL,
    RERANK_TIMEOUT_SECONDS,
)
from core.reranker import NoopReranker, safe_rerank
from core.reranker_http import HTTPReranker
from eval.eval_metrics import hit_at_k, mrr, precision_at_k, recall_at_k
from eval.eval_queries import NEGATIVE_SET, QUERY_SET, category_label
from tools.hybrid_search import searcher


def evaluate_ranked(ranked_ids, gold_ids, k=5):
    if k <= 0:
        raise ValueError("k must be positive")
    gold = set(gold_ids or [])
    first = None
    for index, item_id in enumerate(ranked_ids or [], 1):
        if item_id in gold:
            first = index
            break
    recall, ceiling = recall_at_k(ranked_ids or [], gold, k)
    return {
        "top1": bool(ranked_ids and ranked_ids[0] in gold),
        "hit": hit_at_k(ranked_ids or [], gold, k),
        "first_rank": first,
        "mrr": mrr(ranked_ids or [], gold),
        "p_at_5": precision_at_k(ranked_ids or [], gold, k),
        "recall_at_5": recall,
        "ceil_at_5": ceiling,
        "top": list(ranked_ids or [])[:k],
    }


def gate_result(baseline, rerank, reranker_enabled=True):
    reasons = []
    if not reranker_enabled:
        reasons.append("reranker is disabled; Noop mode is not model performance")
    if rerank["hit_at_5"] < baseline["hit_at_5"]:
        reasons.append("Hit@5 dropped")
    if rerank["mrr"] < baseline["mrr"] + 0.025:
        reasons.append("MRR improvement below 0.025")
    if rerank["top1_hits"] < baseline["top1_hits"] + 5:
        reasons.append("fewer than 5 non-Top-1 queries moved to rank 1")
    if rerank.get("added_p95_ms", 999999) > 300:
        reasons.append("rerank P95 overhead exceeds 300ms")
    if rerank.get("empty_rate", 0.0) < 1.0:
        reasons.append("negative EmptyRate dropped below 1.00")
    return {"passed": not reasons, "reason": "; ".join(reasons)}


def _reranker():
    if not RERANK_ENABLED:
        return NoopReranker()
    return HTTPReranker(
        base_url=RERANK_BASE_URL,
        api_key=RERANK_API_KEY,
        model=RERANK_MODEL,
    )


def _ids(items):
    return [int(item["id"]) for item in items if item.get("id") is not None]


def _collect(mode, keyword, gold):
    started = time.perf_counter()
    if mode == "baseline":
        items = searcher.retrieve_candidates(keyword, "tb_hazard_case", vector_k=3, keyword_k=3)
    elif mode == "expanded":
        items = searcher.retrieve_candidates(
            keyword, "tb_hazard_case",
            vector_k=RERANK_CANDIDATE_K, keyword_k=RERANK_CANDIDATE_K,
        )
    elif mode == "rerank":
        items = searcher.retrieve_candidates(
            keyword, "tb_hazard_case",
            vector_k=RERANK_CANDIDATE_K, keyword_k=RERANK_CANDIDATE_K,
        )
        items = safe_rerank(
            _reranker(), keyword, items, RERANK_FINAL_K,
            timeout_seconds=RERANK_TIMEOUT_SECONDS,
        )
    else:
        raise ValueError(f"unknown mode: {mode}")
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    metrics = evaluate_ranked(_ids(items), gold, RERANK_FINAL_K)
    metrics["latency_ms"] = elapsed_ms
    return metrics


def summarize_records(rows, negative_empty=0, negative_total=0):
    if not rows:
        return {
            "hit_at_5": 0.0,
            "mrr": 0.0,
            "top1_hits": 0,
            "p_at_5": 0.0,
            "recall_at_5": 0.0,
            "empty_rate": negative_empty / max(1, negative_total),
            "p95_ms": 0.0,
        }
    count = len(rows)
    return {
        "hit_at_5": sum(1.0 for row in rows if row["hit"]) / count,
        "mrr": sum(row["mrr"] for row in rows) / count,
        "top1_hits": sum(1 for row in rows if row["top1"]),
        "p_at_5": sum(row["p_at_5"] for row in rows) / count,
        "recall_at_5": sum(row["recall_at_5"] for row in rows) / count,
        "empty_rate": negative_empty / max(1, negative_total),
        "p95_ms": _p95([row["latency_ms"] for row in rows]),
    }


def _failure_samples(rows):
    return [
        {
            "query": row["query"],
            "label": row["label"],
            "style": row["style"],
            "first_rank": row["first_rank"],
            "hit": row["hit"],
            "top": row["top"],
        }
        for row in rows
        if not row["top1"]
    ]


def _p95(values):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]


def main():
    from eval.eval_retrieval import load_gold_ids, production_keyword
    gold_by_label = load_gold_ids()
    modes = ("baseline", "expanded", "rerank")
    records = {mode: [] for mode in modes}
    negatives = {mode: 0 for mode in modes}

    for item in QUERY_SET:
        keyword = production_keyword(item["subcategory"], "槽位有值(schema键)")
        label = category_label(item["major"], item["subcategory"])
        gold = gold_by_label.get(label, set())
        for mode in modes:
            row = _collect(mode, keyword, gold)
            row.update({
                "query": item["query"],
                "label": label,
                "style": item["style"],
            })
            records[mode].append(row)

    for item in NEGATIVE_SET:
        for mode in modes:
            metrics = _collect(mode, item["query"], set())
            if not metrics["top"]:
                negatives[mode] += 1

    summaries = {
        mode: summarize_records(records[mode], negatives[mode], len(NEGATIVE_SET))
        for mode in modes
    }

    baseline_p95 = summaries["baseline"]["p95_ms"]
    summaries["expanded"]["added_p95_ms"] = max(
        0.0, summaries["expanded"]["p95_ms"] - baseline_p95
    )
    summaries["rerank"]["added_p95_ms"] = max(
        0.0, summaries["rerank"]["p95_ms"] - baseline_p95
    )

    gate = gate_result(
        summaries["baseline"],
        summaries["rerank"],
        reranker_enabled=RERANK_ENABLED,
    )
    payload = {
        "date": "2026-11-27",
        "rerank_enabled": RERANK_ENABLED,
        "model_mode": "http" if RERANK_ENABLED else "noop",
        "candidate_k": RERANK_CANDIDATE_K,
        "final_k": RERANK_FINAL_K,
        "model": RERANK_MODEL,
        "counts": {
            "case_count": sum(len(ids) for ids in gold_by_label.values()),
            "query_count": len(QUERY_SET),
            "negative_count": len(NEGATIVE_SET),
        },
        "summaries": summaries,
        "failure_samples": {
            mode: _failure_samples(records[mode])
            for mode in modes
        },
        "gate": gate,
    }
    out = Path(_AI_ROOT) / "db" / "eval_rerank_output.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if gate["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
