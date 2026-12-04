# 任务契约：BM25 关键词检索合入当前集成候选主线

- 状态：已批准（2026-12-04）
- 创建时间：2026-12-04
- 推荐集成基线：`codex/hazard-lock-transaction-boundary` @ `2f9bfb41216baa428fc9e01fe3e18b98a3f24589`
- BM25 来源提交：`d81c9ad1f7d8563726c1f291a1014537260436c1`
- 来源分支：`codex/bm25-retrieval`

## 目标

将 BM25 关键词检索从 `codex/bm25-retrieval` 集成到当前候选主线：只移植 BM25 提交本身，保留基线中的 Provider Resilience、AI 建单幂等和 Redisson 锁事务修复，同时解决 `config.py`、`server.py`、`.env.example` 的集成冲突。

## 验收标准

- [x] 新建独立集成分支，基线取决于用户最终确认；不得直接在当前脏工作区操作。
- [x] 只 cherry-pick `d81c9ad` 的 13 个 BM25 文件，不把来源分支中的地址确认计划等无关文档带入。
- [x] `ai-module/tools/hybrid_search.py` 使用 `bm25_search`，不再保留原 `keyword_search` 实现。
- [x] Provider Resilience 的配置、模型槽位、启动逻辑和依赖保持不回退。
- [x] BM25 依赖、索引缓存、失效、预热和降级路径在合并后的 `config.py` / `server.py` 中保持可用。
- [x] 定向 Python 测试、检索契约测试、全量离线 Python 回归和语法检查通过。
- [x] 若数据库环境允许，重跑 BM25 检索评估并与 `docs/evidence/2026-11-29-bm25-retrieval-eval.txt` 对照；无法运行时必须如实记录原因，不得声称复测通过。
- [x] 只读验证子代理返回 Ready，确认无无关历史文件、无 Provider Resilience 回退、测试证据有效。
- [x] 完成报告、项目状态和决定记录更新；分支已提交并推送。

## 本次不做什么

- 不整分支 merge `codex/bm25-retrieval`。
- 不把来源分支中的地址确认计划、前端或其他非 BM25 提交合入。
- 不重写 BM25 算法、索引结构或检索阈值。
- 不修改 Java、MQ、数据库 Schema 或前端。
- 不直接部署 AI 服务，不修改远端运行环境。
- 不直接合并 `origin/main` 或创建 PR，除非用户另行确认。
- 不通过降低测试标准、跳过失败用例或修改 CI 配置来获得通过。

## 约束

- 遵循 TDD/回归优先：先确认当前主线没有 BM25，再完成最小移植，随后运行定向与全量测试。
- 使用独立 Git worktree，禁止污染 `E:\java\newProject` 当前未提交工作区。
- 冲突解决原则：`hybrid_search.py` 采用 BM25 版本；`config.py`、`server.py`、`.env.example` 必须合并 Provider Resilience 与 BM25 双方改动，禁止简单覆盖。
- 不引入来源分支中的旧基线文件或无关历史。
- 若 cherry-pick 连续三轮无法稳定通过，停止并要求用户决策。

## 停止条件

- 用户确认目标基线和本契约。
- BM25 已进入独立集成分支，Provider Resilience 无回退。
- 定向测试、全量 Python 回归、语法检查和可执行的评估验证均通过。
- 只读审查 Ready。
- 完成报告、项目状态、下一动作和证据路径已提交，工作树干净。

## 验证方式

- 基线确认：
  - `git show <target>:ai-module/tools/hybrid_search.py` 不含 BM25
  - `git show d81c9ad:ai-module/tools/hybrid_search.py` 含 BM25
- 定向测试：
  - `python -m pytest -q tests/test_bm25_search.py tests/test_keyword_search_tokens.py tests/test_retrieval_contract.py`
- 全量离线回归：
  - `OPENDESIGN_API_KEY=ci-dummy MIMO_API_KEY=ci-dummy python -m pytest -q --ignore=tests/test_memory_store.py`
- 语法检查：
  - `python -m py_compile config.py server.py tools/bm25_search.py tools/hybrid_search.py`
- 差异检查：
  - `git diff --check <target>..HEAD`
- 预期结果：定向、全量、语法和差异检查全部通过；Provider Resilience 相关测试不回归。
- 证据路径：`.workflow/evidence/2026-12-04-bm25-mainline-integration-report.md`

## 审批

请明确回复以下之一：

- `批准契约`：以 `2f9bfb4` 为基线，创建 `codex/bm25-mainline-integration` 并开始集成。
- `修改契约：<内容>`：更换目标基线或调整范围。
- `拒绝契约`：暂不实施。