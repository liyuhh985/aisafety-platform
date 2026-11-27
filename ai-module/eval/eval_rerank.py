# -*- coding: utf-8 -*-
"""Read-only comparison of baseline, filtered candidates, and reranking."""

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
from core.reranker import NoopReranker, safe_rerank_outcome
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
    if rerank["hit_at_5"] < 1.0:
        reasons.append("Hit@5 fell below 1.000")
    if rerank["mrr"] < baseline["mrr"] + 0.025:
        reasons.append("MRR improvement below 0.025")
    top1_moves = rerank.get(
        "top1_moves", rerank["top1_hits"] - baseline["top1_hits"]
    )
    if top1_moves < 5:
        reasons.append("fewer than 5 non-Top-1 queries moved to rank 1")
    if reranker_enabled:
        attempts = int(rerank.get("rerank_attempts", 0))
        successes = int(rerank.get("rerank_successes", 0))
        if attempts <= 0 or successes < attempts:
            reasons.append("reranker successful responses below attempts")
    if rerank.get("rerank_p95_ms", 999999) > 300:
        reasons.append("rerank P95 overhead exceeds 300ms")
    if rerank.get("added_p95_ms", 999999) > 500:
        reasons.append("end-to-end added P95 exceeds 500ms")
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


def _record(items, gold, retrieval_ms, rerank_ms=0.0,
            rerank_outcome=None, candidate_count=None, gold_in_candidates=None):
    metrics = evaluate_ranked(_ids(items), gold, RERANK_FINAL_K)
    if gold_in_candidates is None:
        gold_in_candidates = bool(set(_ids(items)) & set(gold))
    metrics.update({
        "latency_ms": retrieval_ms + rerank_ms,
        "retrieval_latency_ms": retrieval_ms,
        "rerank_latency_ms": rerank_ms,
        "candidate_count": (
            int(candidate_count) if candidate_count is not None else len(items)
        ),
        "gold_in_candidates": bool(gold_in_candidates),
        "rerank_attempted": rerank_outcome is not None,
        "rerank_success": bool(rerank_outcome and rerank_outcome["used_reranker"]),
        "rerank_fallback_reason": (
            rerank_outcome["fallback_reason"] if rerank_outcome else None
        ),
        "rerank_reranked_count": (
            rerank_outcome["reranked_count"] if rerank_outcome else 0
        ),
        "rerank_filled_from_original": (
            rerank_outcome["filled_from_original"] if rerank_outcome else 0
        ),
    })
    return metrics


def _collect_baseline(keyword, gold):
    retrieval_started = time.perf_counter()
    items = searcher.retrieve_candidates(
        keyword, "tb_hazard_case", vector_k=3, keyword_k=3
    )
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000.0
    return _record(items, gold, retrieval_ms)


def _collect_candidate_pair(keyword, gold, major_code, reranker):
    retrieval_started = time.perf_counter()
    if major_code:
        items = searcher.retrieve_rerank_candidates(
            keyword, "tb_hazard_case",
            major_code=major_code,
            vector_k=RERANK_CANDIDATE_K,
            keyword_k=RERANK_CANDIDATE_K,
        )
    else:
        # Negative queries have no hazard major; upstream scope guard blocks them.
        items = searcher.retrieve_candidates(
            keyword, "tb_hazard_case", vector_k=3, keyword_k=3
        )
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000.0
    candidate_count = len(items)
    gold_in_candidates = bool(set(_ids(items)) & set(gold))
    candidate_record = _record(
        items, gold, retrieval_ms, candidate_count=candidate_count,
        gold_in_candidates=gold_in_candidates,
    )

    rerank_started = time.perf_counter()
    rerank_outcome = safe_rerank_outcome(
        reranker, keyword, items, RERANK_FINAL_K,
        timeout_seconds=RERANK_TIMEOUT_SECONDS,
        require_score=RERANK_ENABLED,
    )
    rerank_ms = (time.perf_counter() - rerank_started) * 1000.0
    rerank_record = _record(
        rerank_outcome["items"], gold, retrieval_ms, rerank_ms,
        rerank_outcome=rerank_outcome, candidate_count=candidate_count,
        gold_in_candidates=gold_in_candidates,
    )
    return candidate_record, rerank_record


def summarize_records(rows, negative_empty=0, negative_total=0):
    if not rows:
        return {
            "hit_at_5": 0.0,
            "mrr": 0.0,
            "top1_hits": 0,
            "p_at_5": 0.0,
            "recall_at_5": 0.0,
            "empty_rate": negative_empty / max(1, negative_total),
            "avg_candidate_count": 0.0,
            "gold_in_candidates_rate": 0.0,
            "p50_ms": 0.0,
            "p95_ms": 0.0,
            "retrieval_p50_ms": 0.0,
            "retrieval_p95_ms": 0.0,
            "rerank_p50_ms": 0.0,
            "rerank_p95_ms": 0.0,
            "rerank_attempts": 0,
            "rerank_successes": 0,
            "rerank_fallbacks": 0,
            "rerank_fallback_reasons": {},
        }
    count = len(rows)
    latencies = [row.get("latency_ms", 0.0) for row in rows]
    retrieval_latencies = [
        row.get("retrieval_latency_ms", row.get("latency_ms", 0.0))
        for row in rows
    ]
    rerank_latencies = [row.get("rerank_latency_ms", 0.0) for row in rows]
    fallback_reasons = {}
    for row in rows:
        reason = row.get("rerank_fallback_reason")
        if reason:
            fallback_reasons[reason] = fallback_reasons.get(reason, 0) + 1
    return {
        "hit_at_5": sum(1.0 for row in rows if row["hit"]) / count,
        "mrr": sum(row["mrr"] for row in rows) / count,
        "top1_hits": sum(1 for row in rows if row["top1"]),
        "p_at_5": sum(row["p_at_5"] for row in rows) / count,
        "recall_at_5": sum(row["recall_at_5"] for row in rows) / count,
        "empty_rate": negative_empty / max(1, negative_total),
        "avg_candidate_count": sum(row.get("candidate_count", 0) for row in rows) / count,
        "gold_in_candidates_rate": sum(1 for row in rows if row.get("gold_in_candidates")) / count,
        "p50_ms": _p50(latencies),
        "p95_ms": _p95(latencies),
        "retrieval_p50_ms": _p50(retrieval_latencies),
        "retrieval_p95_ms": _p95(retrieval_latencies),
        "rerank_p50_ms": _p50(rerank_latencies),
        "rerank_p95_ms": _p95(rerank_latencies),
        "rerank_attempts": sum(1 for row in rows if row.get("rerank_attempted")),
        "rerank_successes": sum(1 for row in rows if row.get("rerank_success")),
        "rerank_fallbacks": sum(
            1 for row in rows
            if row.get("rerank_attempted") and not row.get("rerank_success")
        ),
        "rerank_fallback_reasons": fallback_reasons,
    }


def _failure_samples(rows):
    return [
        {
            "query": row["query"],
            "label": row["label"],
            "style": row["style"],
            "first_rank": row["first_rank"],
            "hit": row["hit"],
            "candidate_count": row.get("candidate_count", 0),
            "gold_in_candidates": row.get("gold_in_candidates", False),
            "top": row["top"],
            "rerank_fallback_reason": row.get("rerank_fallback_reason"),
        }
        for row in rows
        if not row["top1"]
    ]


def _percentile(values, fraction):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * fraction))]


def _p50(values):
    return _percentile(values, 0.50)


def _p95(values):
    return _percentile(values, 0.95)


def main():
    from eval.eval_retrieval import load_gold_ids, production_keyword
    gold_by_label = load_gold_ids()
    modes = ("baseline", "candidates", "rerank")
    records = {mode: [] for mode in modes}
    negatives = {mode: 0 for mode in modes}
    reranker = _reranker()

    for item in QUERY_SET:
        keyword = production_keyword(item["subcategory"], "槽位有值(schema键)")
        label = category_label(item["major"], item["subcategory"])
        gold = gold_by_label.get(label, set())
        baseline_row = _collect_baseline(keyword, gold)
        candidate_row, rerank_row = _collect_candidate_pair(
            keyword, gold, item["major"], reranker
        )
        for mode, row in (
            ("baseline", baseline_row),
            ("candidates", candidate_row),
            ("rerank", rerank_row),
        ):
            row.update({
                "query": item["query"],
                "label": label,
                "style": item["style"],
            })
            records[mode].append(row)

    for item in NEGATIVE_SET:
        baseline_row = _collect_baseline(item["query"], set())
        candidate_row, rerank_row = _collect_candidate_pair(
            item["query"], set(), "", reranker
        )
        for mode, row in (
            ("baseline", baseline_row),
            ("candidates", candidate_row),
            ("rerank", rerank_row),
        ):
            if not row["top"]:
                negatives[mode] += 1

    summaries = {
        mode: summarize_records(records[mode], negatives[mode], len(NEGATIVE_SET))
        for mode in modes
    }
    summaries["rerank"]["top1_moves"] = sum(
        1 for baseline_row, rerank_row in zip(records["baseline"], records["rerank"])
        if not baseline_row["top1"] and rerank_row["top1"]
    )
    summaries["rerank"]["top1_regressions"] = sum(
        1 for baseline_row, rerank_row in zip(records["baseline"], records["rerank"])
        if baseline_row["top1"] and not rerank_row["top1"]
    )
    summaries["candidates"]["added_p95_ms"] = _p95([
        row["latency_ms"] - baseline_row["latency_ms"]
        for baseline_row, row in zip(records["baseline"], records["candidates"])
    ])
    summaries["rerank"]["added_p95_ms"] = _p95([
        row["latency_ms"] - baseline_row["latency_ms"]
        for baseline_row, row in zip(records["baseline"], records["rerank"])
    ])

    gate = gate_result(
        summaries["baseline"],
        summaries["rerank"],
        reranker_enabled=RERANK_ENABLED,
    )
    rerank_summary = summaries["rerank"]
    if not RERANK_ENABLED:
        effective_model_mode = "noop"
    elif (rerank_summary["rerank_attempts"] > 0
          and rerank_summary["rerank_successes"] == rerank_summary["rerank_attempts"]):
        effective_model_mode = "http"
    else:
        effective_model_mode = "fallback"
    payload = {
        "date": "2026-11-27",
        "rerank_enabled": RERANK_ENABLED,
        "model_mode": "http" if RERANK_ENABLED else "noop",
        "effective_model_mode": effective_model_mode,
        "oracle_major_filter": True,
        "gate_policy": {
            "hit_at_5_min": 1.0,
            "mrr_absolute_improvement_min": 0.025,
            "top1_moves_min": 5,
            "rerank_p95_ms_max": 300.0,
            "end_to_end_added_p95_ms_max": 500.0,
            "negative_empty_rate_min": 1.0,
        },
        "candidate_policy": {
            "baseline": "vector_k=3, keyword_k=3, existing merge",
            "candidates": "vector_k=5, keyword_k=5, major filter, id dedupe, no source-priority truncation",
            "final_k": RERANK_FINAL_K,
        },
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
