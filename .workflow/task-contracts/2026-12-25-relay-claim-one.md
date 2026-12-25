# 任务契约

## 目标

- `RelayWorker.run_once` 改为逐条 `_claim`，只投递 `_claim` 返回 `True` 的候选行，移除 `_claim_batch` 及其回退补领逻辑。

## 分支与基线

- 基线：`origin/main@9ffd00c6d4dd784fd7219a9674abeba822a3b0f9`（已 `git fetch origin`）
- 任务分支：`codex/fix-relay-claim-one`
- 工作树：独立临时 worktree（仓库外）（主工作区原有两个未跟踪文件，不在本工作树中触碰）
- 依赖分支与合并顺序：无
- 合并后清理：删除本地分支、删除远端分支、移除工作树

## 验收标准

- [ ] 删除 `_claim_batch`；每条候选行恰好独立调用一次 `_claim`，不以 SELECT 快照或批量返回推断归属。
- [ ] 部分领取成功时只投递并标记成功领取的行；未领取成功的行不投递、不改 PUBLISHED。
- [ ] 新增单元测试覆盖逐条领取与部分领取成功；Relay 测试文件全绿，只读验证审查 Ready。

## 本次不做什么

- 不改 `SELECT` 与 `_claim` 的 SQL 可领取条件、`retry_count`、`_mark_retry` 语义。
- 不改 Java 侧或 MQ 拓扑；不额外捕获 `_claim` 内部数据库异常改变整轮错误边界（保持既有 `_claim` 抛错由 `run_forever` 兜底行为）。

## 约束

- 不修改无关代码；不通过降低测试标准伪装通过；超出范围先获用户确认。
- 不提交 API key、`.env.bak_*`、本地路径配置或运行时产物（证据文档按 `.workflow` 惯例记录，不泄露私钥）。

## 停止条件

- 验收标准全部有证据；验证命令通过；没有范围外改动；完成只读审查与完成报告并更新 `.workflow/project-status.md`。

## 验证方式

- 命令：`python -m pytest ai-module/tests/test_hazard_create_queue.py`（工作树内，必要时指定工作目录/环境）
- 预期结果：全部通过，无回归。
- 证据路径：`.workflow/evidence/2026-12-25-relay-claim-one-report.md`
