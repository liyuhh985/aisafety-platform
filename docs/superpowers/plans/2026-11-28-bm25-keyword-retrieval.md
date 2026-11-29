# BM25 Keyword Retrieval Migration Plan

> 状态：已完成并上线

> **For agentic workers:** Execute tasks in order with TDD. Do not retain the old LIKE branch after cutover.

**Goal:** Replace token-count `LIKE` keyword retrieval with a real BM25 index while preserving the existing hybrid retrieval contract.

**Architecture:** A new `tools/bm25_search.py` owns Chinese tokenization, BM25 index snapshots, cache refresh, and result hydration. `HybridSearcher.keyword_search` delegates to it; vector search and report formatting remain unchanged.

**Tech Stack:** Python, MySQL, jieba, rank-bm25, pytest.

## Global Constraints

- BM25 is the only keyword scorer after cutover.
- No silent fallback to the old `LIKE` scorer.
- BM25 failure degrades to vector-only retrieval with a warning.
- Existing keyword result dict shape must remain compatible.
- All behavior changes start with a failing test.

---

### Task 1: Add BM25 runtime and pure tests

**Files:**
- Modify: `ai-module/requirements.txt`
- Create: `ai-module/tools/bm25_search.py`
- Replace: `ai-module/tests/test_keyword_search_tokens.py`

- [x] Add failing tests for Chinese tokenization, BM25 relevance, empty query, limit, result shape, cache invalidation.
- [x] Run tests and confirm they fail because BM25 module is absent.
- [x] Add `jieba` and `rank-bm25` dependencies.
- [x] Implement tokenizer, table specs, BM25 snapshot, and cache.
- [x] Run the tests and confirm they pass.

### Task 2: Cut over HybridSearcher keyword branch

**Files:**
- Modify: `ai-module/tools/hybrid_search.py`
- Modify: `ai-module/tests/test_retrieval_contract.py`
- Modify: `ai-module/tests/test_retrieval_import.py` if imports change

- [x] Add a failing test proving `keyword_search` delegates to BM25 and does not execute SQL.
- [x] Replace the LIKE/rank implementation with a BM25 delegate.
- [x] Add vector-only degradation when BM25 raises.
- [x] Preserve cancellation and timeout behavior.
- [x] Run retrieval tests.

### Task 3: Run retrieval evaluation

**Files:**
- Read: `ai-module/eval/eval_retrieval.py`
- Write: `docs/evidence/2026-11-29-bm25-retrieval-eval.txt`

- [x] Run the existing 66-query evaluation against the new branch.
- [x] Compare `Hit@5`, `MRR`, `P@5`, `P@ret`, EmptyRate.
- [x] Record cold and warm BM25 latency.
- [x] If metrics regress materially, diagnose before changing fusion order.

### Task 4: Verify application tests

- [x] Run Python tests.
- [x] Run frontend tests/build only if an API contract changed.
- [x] Run Java tests only if response format changed.

### Task 5: Deploy and smoke test

- [x] Install runtime dependencies in the production venv.
- [x] Sync changed Python files.
- [x] Restart AI service.
- [x] Verify `/api/ai/health`.
- [x] Run a real case search and regulation search.
- [x] Record deployment hash and evidence.


