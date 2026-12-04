# BM25 关键词检索合入集成分支 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `d81c9ad` 的 BM25 关键词检索移植到 `codex/hazard-lock-transaction-boundary @ 2f9bfb4` 的新集成分支，保留 Provider Resilience 与工单修复，不引入来源分支中的无关提交。

**Architecture:** 只 cherry-pick BM25 提交本身；`hybrid_search.py` 整体采用 BM25 版本，`config.py`、`server.py`、`.env.example` 做双向合并。完成后运行 BM25 定向测试、检索契约测试、全量 Python 回归和只读审查。

**Tech Stack:** Python 3.11、jieba、rank-bm25、pytest、FastAPI、MySQL/Milvus 检索、Git cherry-pick、GitHub Actions。

## Global Constraints

- 集成分支：`codex/bm25-mainline-integration`
- 目标基线：`2f9bfb41216baa428fc9e01fe3e18b98a3f24589`
- 来源提交：`d81c9ad1f7d8563726c1f291a1014537260436c1`
- 不整分支 merge，不移植 `4905ef6`/`95458ae` 等无关文档提交。
- 不覆盖 Provider Resilience、TraceId、建单幂等或 Redisson 锁修复。
- 不修改 Java、MQ、Schema、前端或 CI 配置。
- 不部署远端服务，不直接合并 `origin/main`。
- 失败不得通过跳过测试或降低门槛处理。

---

### Task 1: 基线确认并 cherry-pick BM25 提交

**Files:**
- Cherry-pick: `d81c9ad`
- Expected conflicts: `ai-module/config.py`, `ai-module/server.py`, `ai-module/.env.example`

**Interfaces:**
- Consumes: 目标分支 `2f9bfb4`，来源提交 `d81c9ad`。
- Produces: 仅包含 BM25 改动的工作树，待解决三处冲突。

- [ ] **Step 1: 确认基线没有 BM25**

```powershell
git merge-base --is-ancestor d81c9ad HEAD
Write-Output "exit=$LASTEXITCODE"
Test-Path ai-module/tools/bm25_search.py
```

Expected: 第一个命令退出码 1；`Test-Path` 输出 `False`。

- [ ] **Step 2: cherry-pick 来源提交并保留来源哈希**

```powershell
git cherry-pick -x d81c9ad
```

Expected: 若干净则生成新提交；若冲突，冲突文件必须只包含 `config.py`、`server.py`、`.env.example` 或可解释的上下文差异。

- [ ] **Step 3: 检查冲突文件**

```powershell
git status --short
git diff --name-only --diff-filter=U
```

Expected: 只处理真实冲突；新文件不应被删除。

---

### Task 2: 双向解决配置与启动冲突

**Files:**
- Modify: `ai-module/config.py`
- Modify: `ai-module/server.py`
- Modify: `ai-module/.env.example`
- Verify: `ai-module/requirements.txt`
- Verify: `ai-module/tools/hybrid_search.py`
- Verify: `ai-module/tools/bm25_search.py`

**Interfaces:**
- Consumes: Provider Resilience 配置 `VISION_*`、`LLM_CIRCUIT_BREAKER_*`、`LLM_RETRY_*`。
- Produces: BM25 配置 `BM25_INDEX_TTL_SECONDS`、`BM25_MIN_MATCH_RATIO`、`BM25_CATEGORY_BONUS`，以及启动期 `warm_bm25_indexes()`。

- [ ] **Step 1: 合并 `config.py`**

保留基线中的 Provider Resilience 配置，并在 `RETRIEVAL_TIMEOUT_SECONDS` 后加入 BM25 配置：

```python
# 关键词 BM25 索引缓存时间；写入后可调用 invalidate_bm25_index 主动刷新。
BM25_INDEX_TTL_SECONDS = float(os.getenv('BM25_INDEX_TTL_SECONDS', '60'))
BM25_MIN_MATCH_RATIO = float(os.getenv('BM25_MIN_MATCH_RATIO', '0.4'))
BM25_CATEGORY_BONUS = float(os.getenv('BM25_CATEGORY_BONUS', '2.0'))
```

- [ ] **Step 2: 合并 `.env.example`**

保留现有 `VISION_*` 和 `LLM_*` 配置，在 `RETRIEVAL_MIN_SCORE=0.48` 后加入：

```dotenv
# BM25 keyword index cache and query specificity gate.
BM25_INDEX_TTL_SECONDS=60
BM25_MIN_MATCH_RATIO=0.4
BM25_CATEGORY_BONUS=2.0
```

- [ ] **Step 3: 合并 `server.py` 启动预热**

在 `_log_backend_choice()` 之后加入 BM25 后台预热块，同时保留 TraceId、建单 worker 和 Provider Resilience 逻辑：

```python
    def _warm_retrieval_indexes():
        try:
            from tools.bm25_search import warm_bm25_indexes
            warm_bm25_indexes()
            logger.info("BM25 retrieval indexes warmed")
        except Exception as exc:  # noqa: BLE001
            logger.warning("BM25 retrieval index warmup failed: %s", type(exc).__name__)

    threading.Thread(
        target=_warm_retrieval_indexes,
        name="bm25-warmup",
        daemon=True,
    ).start()
```

- [ ] **Step 4: 确认非冲突文件和依赖**

```powershell
Select-String -LiteralPath ai-module/tools/hybrid_search.py -Pattern 'bm25_search|def keyword_search'
Get-Content ai-module/requirements.txt | Select-String -Pattern 'jieba|rank-bm25'
```

Expected: `hybrid_search.py` 导入/调用 BM25，不再保留 `def keyword_search`；依赖包含 `jieba==0.42.1` 和 `rank-bm25==0.2.2`。

- [ ] **Step 5: 完成 cherry-pick**

```powershell
git add ai-module/config.py ai-module/server.py ai-module/.env.example
git cherry-pick --continue
```

Expected: 生成保留 `(cherry picked from commit d81c9ad...)` 的集成提交。

---

### Task 3: 定向与全量验证

**Files:**
- Test: `ai-module/tests/test_bm25_search.py`
- Test: `ai-module/tests/test_keyword_search_tokens.py`
- Test: `ai-module/tests/test_retrieval_contract.py`
- Evidence: `.workflow/evidence/2026-12-04-bm25-mainline-integration-report.md`

**Interfaces:**
- Consumes: Task 2 集成后的 BM25 与 Provider Resilience 共存状态。
- Produces: 定向、全量和语法验证证据。

- [ ] **Step 1: 语法检查**

```powershell
Set-Location ai-module
python -m py_compile config.py server.py tools/bm25_search.py tools/hybrid_search.py
```

Expected: 退出码 0。

- [ ] **Step 2: 运行 BM25 定向测试**

```powershell
python -m pytest -q tests/test_bm25_search.py tests/test_keyword_search_tokens.py tests/test_retrieval_contract.py
```

Expected: 全部通过。

- [ ] **Step 3: 运行全量离线回归**

```powershell
$env:OPENDESIGN_API_KEY='ci-dummy'
$env:MIMO_API_KEY='ci-dummy'
python -m pytest -q --ignore=tests/test_memory_store.py
```

Expected: 全部通过；Provider Resilience 与 TraceId 测试不回归。

- [ ] **Step 4: 记录评估边界**

```powershell
git diff --check 2f9bfb4..HEAD
git diff --stat 2f9bfb4..HEAD
```

Expected: 无空白错误；差异只包含 BM25 13 个文件、任务契约和计划。

- [ ] **Step 5: 尽可能重跑检索评估**

在数据库凭据可用时运行现有 BM25 评估命令并保存输出；若数据库不可用，记录具体失败原因，不声称指标复测通过。已有基线证据路径：`docs/evidence/2026-11-29-bm25-retrieval-eval.txt`。

---

### Task 4: 只读审查、提交与收尾

**Files:**
- Create: `.workflow/evidence/2026-12-04-bm25-mainline-integration-report.md`
- Modify: `.workflow/project-status.md`
- Modify: `.workflow/decisions.md`

**Interfaces:**
- Consumes: Task 3 验证证据。
- Produces: Ready/Not Ready 审查结论、完成报告、项目状态和推送分支。

- [ ] **Step 1: 只读审查**

审查必须确认：只带入 BM25 提交；Provider Resilience/TraceId 未回退；BM25 预热与配置正确；没有无关历史文件；测试真实有效。

- [ ] **Step 2: 写完成报告并更新状态**

记录目标基线、cherry-pick 哈希、冲突处理、测试命令/结果、评估是否重跑、剩余风险。

- [ ] **Step 3: 提交与推送**

```powershell
git add .workflow docs/superpowers/plans
git commit -m "docs: record BM25 mainline integration evidence"
git push -u origin codex/bm25-mainline-integration
```

Expected: 分支推送成功，工作树干净。

- [ ] **Step 4: 最终确认**

```powershell
git status --short --branch
git rev-parse HEAD
git rev-parse origin/codex/bm25-mainline-integration
```

Expected: 本地与远端同哈希，工作树干净。