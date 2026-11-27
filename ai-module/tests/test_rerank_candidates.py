import pytest

from tools.hybrid_search import HybridSearcher, RetrievalTimeout


class FakeSearcher(HybridSearcher):
    def __init__(self, vector_results=None, keyword_results=None, error=None):
        self.vector_results = vector_results or []
        self.keyword_results = keyword_results or []
        self.error = error
        self.vector_calls = []
        self.keyword_calls = []

    def vector_search(self, query, table, top_k=3, cancellation=None, deadline=None):
        self.vector_calls.append((query, table, top_k))
        if self.error:
            raise self.error
        return [dict(item) for item in self.vector_results]

    def keyword_search(self, keyword, table, limit=3, cancellation=None, timeout_seconds=None):
        self.keyword_calls.append((keyword, table, limit))
        return [dict(item) for item in self.keyword_results]


def test_retrieve_candidates_expands_window_and_deduplicates():
    searcher = FakeSearcher(
        vector_results=[
            {"id": 1, "title": "v1"},
            {"id": 2, "title": "v2"},
        ],
        keyword_results=[
            {"id": 2, "title": "k2"},
            {"id": 3, "title": "k3"},
        ],
    )

    result = searcher.retrieve_candidates(
        "query", "tb_hazard_case", vector_k=10, keyword_k=10
    )

    assert [item["id"] for item in result] == [1, 2, 3]
    assert searcher.vector_calls == [("query", "tb_hazard_case", 10)]
    assert searcher.keyword_calls == [("query", "tb_hazard_case", 10)]


def test_retrieve_candidates_propagates_vector_errors():
    searcher = FakeSearcher(error=RetrievalTimeout("timeout"))

    with pytest.raises(RetrievalTimeout):
        searcher.retrieve_candidates("query", "tb_hazard_case")
