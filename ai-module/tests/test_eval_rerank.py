from eval.eval_rerank import evaluate_ranked, gate_result


def test_evaluate_ranked_reports_first_rank_and_mrr():
    result = evaluate_ranked([8, 2, 7, 3], {2, 3, 9}, k=5)

    assert result["top1"] is False
    assert result["hit"] is True
    assert result["first_rank"] == 2
    assert result["mrr"] == 0.5
    assert result["p_at_5"] == 2 / 5
    assert result["recall_at_5"] == 2 / 3


def test_gate_result_rejects_hit_drop():
    baseline = {"hit_at_5": 1.0, "mrr": 0.875, "top1_hits": 50, "empty_rate": 1.0}
    rerank = {"hit_at_5": 0.984, "mrr": 0.920, "top1_hits": 58, "empty_rate": 1.0,
              "added_p95_ms": 100}

    result = gate_result(baseline, rerank)
    assert result["passed"] is False
    assert "Hit@5" in result["reason"]


def test_gate_result_accepts_all_thresholds():
    baseline = {"hit_at_5": 1.0, "mrr": 0.875, "top1_hits": 50, "empty_rate": 1.0}
    rerank = {"hit_at_5": 1.0, "mrr": 0.905, "top1_hits": 55, "empty_rate": 1.0,
              "added_p95_ms": 250}

    result = gate_result(baseline, rerank)
    assert result["passed"] is True
