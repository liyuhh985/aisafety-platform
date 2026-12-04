import math
import os
import subprocess
import sys
from itertools import count
from pathlib import Path

import pytest

from tools.bm25_search import BM25IndexStore, tokenize


def _case(case_id, title, description, category="消防安全/消防通道占用"):
    return {
        "id": case_id,
        "title": title,
        "description": description,
        "category": category,
        "severity": "高",
        "city": "三明",
        "casualties": "",
        "cause": "",
        "rectification": "",
        "regulation_ref": "",
        "verdict": "",
    }


def test_chinese_tokenizer_keeps_meaningful_search_terms():
    tokens = tokenize("消防通道占用，纸箱、废旧家具长期堵塞")

    assert "消防通道" in tokens
    assert "占用" in tokens
    assert "纸箱" in tokens
    assert "家具" in tokens
    assert all(token.strip() for token in tokens)


def test_tokenizer_drops_stopwords_and_punctuation():
    tokens = tokenize("这个是 在 楼道 的 纸箱。")

    assert "这个" not in tokens
    assert "的" not in tokens
    assert "纸箱" in tokens


def test_bm25_ranks_rare_matching_case_first():
    rows = [
        _case(1, "小区消防通道被纸箱堵塞", "纸箱和废旧家具长期堵住通道"),
        _case(2, "消防设施无水", "消火栓没有水压", "消防安全/消防设施故障"),
        _case(3, "摊贩占道经营", "三轮车占用半条人行道", "交通与通行/占道经营/乱堆乱放"),
    ]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    results = store.search("消防通道 纸箱", "tb_hazard_case", limit=2)

    assert results
    assert results[0]["id"] == 1
    assert results[0]["match_score"] > 0


def test_bm25_matches_each_domain_without_sql_like():
    rows = [
        _case(1, "消防通道被纸箱堵塞", "长期堆放可燃物"),
        _case(2, "消防设施无水", "消火栓没有水压", "消防安全/消防设施故障"),
        _case(3, "摊贩占道经营", "三轮车占用半条人行道", "交通与通行/占道经营/乱堆乱放"),
    ]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    fire = store.search("消火栓 无水", "tb_hazard_case", limit=1)
    traffic = store.search("三轮车 人行道 占道经营", "tb_hazard_case", limit=1)

    assert fire[0]["id"] == 2
    assert traffic[0]["id"] == 3


def test_empty_query_does_not_load_or_search_the_index():
    calls = count()

    def loader(table, cancellation, timeout):
        next(calls)
        return []

    store = BM25IndexStore(loader=loader, ttl_seconds=60)

    assert store.search("", "tb_hazard_case") == []
    assert next(calls) == 0


def test_limit_is_applied_after_bm25_ranking():
    rows = [
        _case(1, "消防通道被纸箱堵塞", "纸箱长期堆放"),
        _case(2, "消防通道被废旧家具堵塞", "家具长期堆放"),
        _case(3, "消防通道被车辆占用", "车辆停放", "消防安全/消防通道占用"),
    ]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    results = store.search("消防通道 纸箱", "tb_hazard_case", limit=1)

    assert len(results) == 1
    assert results[0]["id"] == 1


def test_cache_is_reused_and_invalidate_forces_rebuild():
    load_count = 0
    first_rows = [_case(1, "消防通道被纸箱堵塞", "纸箱长期堆放")]

    def loader(table, cancellation, timeout):
        nonlocal load_count
        load_count += 1
        return first_rows

    store = BM25IndexStore(loader=loader, ttl_seconds=60)
    assert store.search("消防通道", "tb_hazard_case")
    assert store.search("纸箱", "tb_hazard_case")
    assert load_count == 1

    first_rows = [_case(2, "消防通道被车辆堵塞", "车辆长期停放")]
    store.invalidate("tb_hazard_case")
    results = store.search("车辆", "tb_hazard_case")

    assert load_count == 2
    assert results[0]["id"] == 2


def test_ttl_expiry_rebuilds_index():
    now = [0.0]
    load_count = 0

    def loader(table, cancellation, timeout):
        nonlocal load_count
        load_count += 1
        return [_case(load_count, f"消防通道案例{load_count}", "通道被堵")]

    store = BM25IndexStore(loader=loader, ttl_seconds=10, clock=lambda: now[0])
    store.search("消防通道", "tb_hazard_case")
    now[0] = 11.0
    store.search("消防通道", "tb_hazard_case")

    assert load_count == 2


def test_regulation_result_keeps_hybrid_contract():
    rows = [{
        "id": 9,
        "law_name": "高层民用建筑消防安全管理规定",
        "article": "第三十七条",
        "content": "禁止在楼梯间停放电动自行车或者充电。",
        "category": "消防安全/电动自行车违规停放/充电",
        "keywords": "电动自行车 楼梯间 充电",
    }]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    result = store.search("电动自行车 楼梯间 充电", "tb_regulation", limit=1)[0]

    assert result["id"] == 9
    assert result["title"].startswith("高层民用建筑消防安全管理规定")
    assert result["description"].startswith("禁止在楼梯间")
    assert result["keywords"] == "电动自行车 楼梯间 充电"
    assert result["match_score"] > 0


def test_keyword_result_is_a_copy_of_cached_row():
    row = _case(1, "消防通道被纸箱堵塞", "纸箱长期堆放")
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: [row], ttl_seconds=60)

    result = store.search("纸箱", "tb_hazard_case", limit=1)[0]
    result["title"] = "changed"

    assert row["title"] == "消防通道被纸箱堵塞"


def test_multi_token_off_domain_query_is_rejected_by_coverage():
    rows = [
        _case(1, "某地连阴雨天气导致外立面脱落", "连续降雨期间发生坠落"),
        _case(2, "上海小区消防通道被占", "车辆违停影响通行"),
        _case(3, "某地消防设施故障", "消火栓无水", "消防安全/消防设施故障"),
    ]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    assert store.search("今天上海天气怎么样", "tb_hazard_case", limit=3) == []


def test_exact_category_segment_anchors_generic_other_label():
    rows = [
        _case(119, "二次供水水箱污染", "水箱长期未清洗", "环境与其他/其他"),
        _case(172, "高空抛掷酒瓶", "玻璃瓶从高处坠落", "建筑安全/高空坠物"),
        _case(261, "废品收购点污染大气", "非法拆解空调压缩机", "环境与其他/其他"),
        _case(300, "其他环境问题其他说明", "其他其他其他", "环境与其他/污水/异味"),
    ]
    store = BM25IndexStore(loader=lambda table, cancellation, timeout: rows, ttl_seconds=60)

    results = store.search("其他 游乐设施", "tb_hazard_case", limit=2)

    assert [row["id"] for row in results] == [119, 261]
    assert all(row["category"] == "环境与其他/其他" for row in results)



def test_warm_builds_index_without_query():
    calls = []

    def loader(table, cancellation, timeout):
        calls.append(table)
        return [_case(1, "消防通道被纸箱堵塞", "纸箱长期堆放")]

    store = BM25IndexStore(loader=loader, ttl_seconds=60)
    store.warm("tb_hazard_case")

    assert calls == ["tb_hazard_case"]

def test_bm25_module_reports_unavailable_when_dependencies_are_blocked(monkeypatch):
    import tools.bm25_search as bm25_module

    monkeypatch.setattr(bm25_module, "jieba", None)
    monkeypatch.setattr(bm25_module, "BM25Plus", None)
    monkeypatch.setattr(bm25_module, "_BM25_IMPORT_ERROR", ImportError("blocked"))

    with pytest.raises(bm25_module.BM25Unavailable):
        bm25_module.bm25_search("消防通道", "tb_hazard_case")


def test_server_import_survives_missing_bm25_dependencies():
    code = r'''
import builtins

_real_import = builtins.__import__

def _blocked_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name in {"jieba", "rank_bm25"} or name.startswith("jieba.") or name.startswith("rank_bm25."):
        raise ImportError("blocked BM25 dependency")
    return _real_import(name, globals, locals, fromlist, level)

builtins.__import__ = _blocked_import
import server
print("server-import-ok")
'''
    ai_root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, OPENDESIGN_API_KEY="ci-dummy", MIMO_API_KEY="ci-dummy")
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ai_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert "server-import-ok" in result.stdout