"""BM25 keyword delegation plus hybrid merge-order regression tests."""
import unittest
from unittest import mock

from tools import hybrid_search
from tools.hybrid_search import HybridSearcher, _tokenize_keyword


class KeywordSearchBM25Tests(unittest.TestCase):
    def setUp(self):
        self.searcher = HybridSearcher.__new__(HybridSearcher)

    def test_tokenize_keyword_is_the_bm25_tokenizer(self):
        tokens = _tokenize_keyword("消防通道占用、私家车")
        self.assertIn("消防通道", tokens)
        self.assertIn("占用", tokens)
        self.assertIn("私家车", tokens)

    def test_empty_keyword_returns_empty_without_db(self):
        with mock.patch.object(hybrid_search, "bm25_search", return_value=[]) as mocked:
            self.assertEqual(self.searcher.keyword_search("", "tb_hazard_case"), [])
        mocked.assert_called_once()

    def test_keyword_search_delegates_to_bm25(self):
        expected = [{"id": 3, "title": "BM25 结果", "match_score": 2.4}]
        with mock.patch.object(hybrid_search, "bm25_search", return_value=expected) as mocked:
            rows = self.searcher.keyword_search("井盖 移位", "tb_hazard_case", limit=2)
        self.assertEqual(rows, expected)
        mocked.assert_called_once_with(
            "井盖 移位", "tb_hazard_case", limit=2,
            cancellation=None, timeout_seconds=hybrid_search.RETRIEVAL_TIMEOUT_SECONDS,
        )

    def test_unknown_table_is_rejected(self):
        with self.assertRaises(ValueError):
            self.searcher.keyword_search("移位", "tb_unknown")


def item(item_id, match_type=None):
    row = {"id": item_id, "title": "t%d" % item_id}
    if match_type:
        row["match_type"] = match_type
    return row


class MergeResultsTests(unittest.TestCase):
    """锁住合并顺序：向量在前、关键词只补尾部名额；按 id 去重；截断 max(k)+2。"""

    def test_vector_comes_first_and_keyword_fills_the_tail(self):
        keyword = [item(101), item(102)]
        vector = [item(1), item(2), item(3)]
        merged = HybridSearcher._merge_results(keyword, vector, 3, 3)
        self.assertEqual([r["id"] for r in merged], [1, 2, 3, 101, 102])
        self.assertEqual([r["match_type"] for r in merged],
                         ["语义", "语义", "语义", "关键词", "关键词"])

    def test_duplicate_ids_keep_the_vector_copy(self):
        keyword = [item(5, "关键词"), item(9, "关键词")]
        vector = [item(5, "语义"), item(6, "语义")]
        merged = HybridSearcher._merge_results(keyword, vector, 3, 3)
        self.assertEqual([r["id"] for r in merged], [5, 6, 9])
        self.assertEqual(merged[0]["match_type"], "语义")
        self.assertEqual(merged[2]["match_type"], "关键词")

    def test_truncated_to_max_window(self):
        keyword = [item(101), item(102), item(103)]
        vector = [item(1), item(2), item(3)]
        merged = HybridSearcher._merge_results(keyword, vector, 3, 3)
        self.assertEqual(len(merged), 5)
        self.assertEqual([r["id"] for r in merged], [1, 2, 3, 101, 102])

    def test_window_follows_the_larger_k(self):
        keyword = [item(101), item(102), item(103)]
        merged = HybridSearcher._merge_results(keyword, [], 2, 3)
        self.assertEqual([r["id"] for r in merged], [101, 102, 103])

    def test_empty_keyword_branch_is_pure_vector(self):
        vector = [item(1), item(2), item(3)]
        merged = HybridSearcher._merge_results([], vector, 3, 3)
        self.assertEqual([r["id"] for r in merged], [1, 2, 3])
        self.assertTrue(all(r["match_type"] == "语义" for r in merged))

    def test_empty_vector_branch_is_pure_keyword(self):
        keyword = [item(101), item(102)]
        merged = HybridSearcher._merge_results(keyword, [], 3, 3)
        self.assertEqual([r["id"] for r in merged], [101, 102])
        self.assertTrue(all(r["match_type"] == "关键词" for r in merged))


if __name__ == "__main__":
    unittest.main()
