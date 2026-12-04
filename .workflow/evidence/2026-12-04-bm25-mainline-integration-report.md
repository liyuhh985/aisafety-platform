# BM25 关键词检索合入集成主线完成报告

## 完成情况

- 目标：将 BM25 关键词检索从 `codex/bm25-retrieval` 移植到当前集成候选主线，保留 Provider Resilience、TraceId、AI 建单幂等和 Redisson 锁事务修复。
- 分支：`codex/bm25-mainline-integration`
- 目标基线：`2f9bfb41216baa428fc9e01fe3e18b98a3f24589`
- 来源提交：`d81c9ad1f7d8563726c1f291a1014537260436c1`
- 关键提交：
  - `e18ed81` docs: define BM25 mainline integration plan
  - `da2d9f4` feat(rag): add cached BM25 keyword retrieval（cherry picked from `d81c9ad`）
  - `eb8be2a` fix(rag): degrade when BM25 dependencies are unavailable
  - `5e056a5` Merge pull request #14 from `codex/bm25-mainline-integration`
- 完成时间：2026-12-04

## 集成内容

- 只 cherry-pick BM25 提交本身的 13 个文件，未整分支 merge，也未带入地址确认等无关提交。
- `HybridSearcher.keyword_search` 改为委托 `tools.bm25_search.bm25_search`，关键字分支不再执行旧 SQL LIKE 检索。
- 新增进程内 BM25Plus 索引、jieba 中文分词、三张检索表快照、60 秒 TTL、主动失效和启动预热。
- `config.py`、`server.py`、`.env.example` 相对基线均为纯新增，Provider Resilience、TraceId、建单 worker 与模型槽位配置保持不回退。
- `requirements.txt` 增加 `jieba==0.42.1`、`rank-bm25==0.2.2`，Dockerfile 会通过 `pip install -r requirements.txt` 安装。
- 修复审查发现的导入期降级缺口：缺少 BM25 依赖时 `server.py` 仍可导入；实际 BM25 调用抛 `BM25Unavailable`，混合检索降级为向量结果，启动预热失败仅记录 warning。

## 验证证据

| 验证 | 结果 | 证据 |
|---|---|---|
| 语法检查 | `python -m py_compile config.py server.py tools/bm25_search.py tools/hybrid_search.py`，退出码 0 | 本地执行 |
| BM25/检索定向测试 | `31 passed`，退出码 0 | 本地执行 |
| Provider Resilience 定向测试 | `48 passed`，退出码 0 | 本地执行 |
| 全量离线回归（合并 main 后） | `1190 passed, 3 skipped, 6 subtests passed`，退出码 0 | 本地执行 |
| 缺失依赖导入测试 | 屏蔽 `jieba`/`rank_bm25` 后 `import server` 成功；BM25 调用抛 `BM25Unavailable` | `tests/test_bm25_search.py` |
| 真实 CI | Java 单测、12 项 Testcontainers IT、Python 全量回归全部通过 | GitHub Actions Runs `47277823854` / `47278917943` / `47281382181` |
| 前端验证 | `23` 项测试通过，Vite production build 通过 | 本地执行 |
| 检索评估 | 本地 `127.0.0.1:3306` MySQL 连接拒绝，未重跑指标；未冒充通过 | `.workflow/evidence/2026-12-04-bm25-eval-not-run.log` |
| 差异检查 | `git diff --check 2f9bfb4..eb8be2a` 退出码 0 | 本分支 |

- CI 日志 SHA256：`40D89D6BB16B16E6682C4C6B5DF020FA77EB727C67763FCD02E25E653D84873E`
- 评估失败日志 SHA256：`BA898D415214686E04B95E9571B3266C75BF7695C3EF60EF299AD018AF04CD1F`
- 历史 BM25 评估基线仍保存在：`docs/evidence/2026-11-29-bm25-retrieval-eval.txt`

## 审查结论

- 第一轮只读审查：Not Ready。发现导入期 BM25 依赖缺失会阻断整个 AI 服务启动，属于 Important。
- 已按 TDD 补 RED：缺失依赖时导入 `server.py` 失败、BM25 不可用异常契约缺失。
- 修复后定向、全量和 CI 重新通过。
- 第二轮只读复审：Ready。上一轮 Important 已关闭，未发现新的 Critical/Important。
- Minor 覆盖缺口：尚未用自动化测试直接进入 FastAPI `_lifespan` 并断言预热 warning；本轮由独立复检验证。

## 剩余风险

- BM25 索引依赖 60 秒 TTL，数据库写入后无自动失效调用，数据更新最多可能陈旧 60 秒。
- `BM25_INDEX_TTL_SECONDS`、`BM25_MIN_MATCH_RATIO`、`BM25_CATEGORY_BONUS` 尚无范围校验。
- 启动预热线程逐表串行；数据库不可达时会告警，剩余表靠运行时懒加载。
- 当前 BM25 索引适合单实例、几千文档规模；多实例或十万级数据需独立搜索服务。
- 因本机 MySQL 不可用，本次没有重新生成检索指标；旧评估仍然有效但不能冒充为本次集成后的新复测。
- PR #14 已合入 `main`，合并提交 `5e056a5`；后续只需补做数据库可用时的真实检索评估与运行观测。

## 停止条件检查

- [x] 只移植 BM25 提交，没有带入无关历史文件。
- [x] Provider Resilience、TraceId、建单幂等与锁事务修复无回退。
- [x] BM25 定向、Provider Resilience、全量和 CI 验证通过。
- [x] 评估失败被如实记录，未冒充通过。
- [x] 只读复审 Ready。
- [x] 完成报告、项目状态和下一步动作写入并提交。