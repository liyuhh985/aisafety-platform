"""In-process BM25 keyword retrieval for hazard cases, regulations, and knowledge."""
from __future__ import annotations

import copy
import logging
import math
import re
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

_BM25_IMPORT_ERROR: ImportError | None = None
try:
    import jieba
    from rank_bm25 import BM25Plus
except ImportError as exc:
    jieba = None
    BM25Plus = None
    _BM25_IMPORT_ERROR = exc


class BM25Unavailable(RuntimeError):
    """Optional BM25 dependencies are unavailable; callers must degrade."""


def _ensure_bm25_available() -> None:
    if _BM25_IMPORT_ERROR is not None or jieba is None or BM25Plus is None:
        missing = getattr(_BM25_IMPORT_ERROR, "name", None) or "jieba/rank_bm25"
        raise BM25Unavailable(f"BM25 dependency unavailable: {missing}") from _BM25_IMPORT_ERROR


from config import BM25_CATEGORY_BONUS, BM25_INDEX_TTL_SECONDS, BM25_MIN_MATCH_RATIO
from core.cancellation import CancellationToken, StreamCancelled
from tools import db_pool

LOGGER = logging.getLogger(__name__)

_STOPWORDS = {
    "这个", "那个", "这些", "那些", "一个", "一种", "以及", "还有", "如果", "但是",
    "因为", "所以", "并且", "进行", "相关", "问题", "情况", "现场", "目前", "已经",
    "可以", "需要", "应该", "没有", "不是", "不能", "就是", "的是", "一个", "我们",
    "你们", "他们", "这里", "那里", "其中", "对于", "通过", "根据", "关于", "由于",
}
_TOKEN_RE = re.compile(r"[\w\u4e00-\u9fff]")


@dataclass(frozen=True)
class BM25TableSpec:
    table: str
    columns: tuple[str, ...]
    weighted_fields: tuple[tuple[str, int], ...]


BM25_TABLE_SPECS: dict[str, BM25TableSpec] = {
    "tb_hazard_case": BM25TableSpec(
        table="tb_hazard_case",
        columns=("id", "title", "description", "category", "severity", "city",
                 "casualties", "cause", "rectification", "regulation_ref", "verdict"),
        weighted_fields=(("category", 3), ("title", 2), ("description", 1)),
    ),
    "tb_regulation": BM25TableSpec(
        table="tb_regulation",
        columns=("id", "law_name", "article", "content", "category", "keywords"),
        weighted_fields=(("category", 2), ("law_name", 2), ("keywords", 3), ("content", 1)),
    ),
    "tb_hazard_knowledge": BM25TableSpec(
        table="tb_hazard_knowledge",
        columns=("id", "title", "content", "category", "region", "source"),
        weighted_fields=(("category", 2), ("title", 2), ("content", 1)),
    ),
}


@lru_cache(maxsize=20000)
def tokenize(text: object) -> tuple[str, ...]:
    """Tokenize Chinese with jieba search mode and remove low-signal terms."""
    _ensure_bm25_available()
    value = str(text or "").strip().lower()
    if not value:
        return ()
    tokens = []
    for raw in jieba.lcut_for_search(value):
        token = raw.strip()
        if not token or token in _STOPWORDS:
            continue
        if not _TOKEN_RE.search(token):
            continue
        if len(token) < 2:
            continue
        tokens.append(token)
    return tuple(tokens)


def _document_tokens(spec: BM25TableSpec, row: dict) -> list[str]:
    tokens: list[str] = []
    for field, weight in spec.weighted_fields:
        value = row.get(field)
        if not value:
            continue
        field_tokens = list(tokenize(value))
        for _ in range(max(0, int(weight))):
            tokens.extend(field_tokens)
    return tokens


def _result_for_row(table: str, row: dict, score: float) -> dict:
    result = copy.deepcopy(row)
    if table == "tb_regulation":
        law_name = str(row.get("law_name") or "").strip()
        article = str(row.get("article") or "").strip()
        result["title"] = " ".join(part for part in (law_name, article) if part)
        result["description"] = row.get("content") or ""
    elif table == "tb_hazard_case":
        result["table"] = table
    result["match_score"] = float(score)
    return result


def _check_cancelled(cancellation: CancellationToken | None) -> None:
    if cancellation:
        cancellation.throw_if_cancelled()


def _load_table_rows(table: str, cancellation: CancellationToken | None,
                      timeout_seconds: float) -> list[dict]:
    spec = BM25_TABLE_SPECS[table]
    _check_cancelled(cancellation)
    pool = db_pool.retrieval_pool()
    conn = pool.acquire()
    closer = lambda: pool.discard(conn)
    if cancellation:
        cancellation.register(closer)
    try:
        columns = ", ".join(spec.columns)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {columns} FROM {table} ORDER BY id ASC")
            raw_rows = cur.fetchall()
        _check_cancelled(cancellation)
        return [dict(zip(spec.columns, row)) for row in raw_rows]
    except StreamCancelled:
        raise
    except Exception as exc:
        _check_cancelled(cancellation)
        raise RuntimeError(f"BM25 index load failed for {table}: {type(exc).__name__}") from exc
    finally:
        if cancellation:
            cancellation.unregister(closer)
        pool.release(conn)


@dataclass
class _Snapshot:
    built_at: float
    rows: list[dict]
    token_sets: list[frozenset[str]]
    index: BM25Plus


class BM25IndexStore:
    """Thread-safe, per-table BM25 index snapshots with TTL refresh."""

    def __init__(self, loader: Callable | None = None, ttl_seconds: float | None = None,
                 clock: Callable[[], float] | None = None):
        self._loader = loader or _load_table_rows
        self._ttl = float(BM25_INDEX_TTL_SECONDS if ttl_seconds is None else ttl_seconds)
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._snapshots: dict[str, _Snapshot] = {}

    def invalidate(self, table: str | None = None) -> None:
        with self._lock:
            if table is None:
                self._snapshots.clear()
            else:
                self._snapshots.pop(table, None)

    def _snapshot(self, table: str, cancellation: CancellationToken | None,
                  timeout_seconds: float) -> _Snapshot:
        spec = BM25_TABLE_SPECS.get(table)
        if spec is None:
            raise ValueError(f"Unsupported retrieval table: {table}")
        _ensure_bm25_available()
        now = self._clock()
        with self._lock:
            cached = self._snapshots.get(table)
            if cached is not None and now - cached.built_at < self._ttl:
                return cached
            rows = self._loader(table, cancellation, timeout_seconds)
            _check_cancelled(cancellation)
            if not isinstance(rows, list):
                rows = list(rows or [])
            tokenized = [_document_tokens(spec, row) for row in rows]
            usable = [(row, tokens) for row, tokens in zip(rows, tokenized) if tokens]
            if not usable:
                snapshot = _Snapshot(built_at=now, rows=[], token_sets=[], index=BM25Plus([["__empty__"]]))
            else:
                usable_rows, usable_tokens = zip(*usable)
                snapshot = _Snapshot(
                    built_at=now,
                    rows=[dict(row) for row in usable_rows],
                    token_sets=[frozenset(tokens) for tokens in usable_tokens],
                    index=BM25Plus([list(tokens) for tokens in usable_tokens]),
                )
            self._snapshots[table] = snapshot
            return snapshot

    def warm(self, table: str, cancellation: CancellationToken | None = None,
             timeout_seconds: float = 10) -> None:
        if table not in BM25_TABLE_SPECS:
            raise ValueError(f"Unsupported retrieval table: {table}")
        self._snapshot(table, cancellation, timeout_seconds)

    def search(self, keyword: str, table: str, limit: int = 3,
               cancellation: CancellationToken | None = None,
               timeout_seconds: float = 10) -> list[dict]:
        query_tokens = list(tokenize(keyword))
        if not query_tokens or limit <= 0:
            return []
        _check_cancelled(cancellation)
        snapshot = self._snapshot(table, cancellation, timeout_seconds)
        if not snapshot.rows:
            return []
        unique_query = frozenset(query_tokens)
        minimum_matches = 1 if len(unique_query) <= 2 else max(
            2, math.ceil(len(unique_query) * BM25_MIN_MATCH_RATIO)
        )
        scores = snapshot.index.get_scores(query_tokens)
        ranked = []
        for row, token_set, score in zip(snapshot.rows, snapshot.token_sets, scores):
            matched = unique_query & token_set
            category_segments = {
                part.strip() for part in str(row.get("category") or "").split("/") if part.strip()
            }
            exact_category = bool(unique_query & category_segments)
            if not exact_category and len(matched) < minimum_matches:
                continue
            value = float(score) + (BM25_CATEGORY_BONUS if exact_category else 0.0)
            if value <= 0:
                continue
            ranked.append((value, int(row.get("id") or 0), row))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        _check_cancelled(cancellation)
        return [_result_for_row(table, row, score)
                for score, _row_id, row in ranked[:limit]]


_DEFAULT_STORE = BM25IndexStore()


def bm25_search(keyword: str, table: str, limit: int = 3,
                cancellation: CancellationToken | None = None,
                timeout_seconds: float = 10) -> list[dict]:
    return _DEFAULT_STORE.search(
        keyword,
        table,
        limit=limit,
        cancellation=cancellation,
        timeout_seconds=timeout_seconds,
    )


def invalidate_bm25_index(table: str | None = None) -> None:
    _DEFAULT_STORE.invalidate(table)



def warm_bm25_indexes() -> None:
    for table in BM25_TABLE_SPECS:
        _DEFAULT_STORE.warm(table)
