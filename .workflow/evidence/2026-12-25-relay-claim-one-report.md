# Outbox Relay 逐条 Claim 修复完成报告

## 完成情况

- 目标：去掉 `RelayWorker` 批量 `_claim_batch` 与部分命中回退重领，改为逐条 `_claim`，只投递实际领取成功的行。
- 改动：
  - `ai-module/tools/hazard_create_queue.py`：`run_once` 对候选行逐条调用 `_claim(conn, row[0])`，集合只收录返回 `True` 的 id；删除 `_claim_batch`。
  - `ai-module/tests/test_hazard_create_queue.py`：新增部分领取成功只投递已领行、且不存在批量 claim 接口的回归测试。
- 完成时间：2026-12-25

## 分支与工作树

- 基线：`origin/main@9ffd00c6d4dd784fd7219a9674abeba822a3b0f9`
- 任务分支：`codex/fix-relay-claim-one`
- 工作树：独立临时 worktree（仓库外）
- PR：https://github.com/liyuhh985/aisafety-platform/pull/74（commit `4af7734`）
- 合并 commit：待合入后补充
- 本地分支：待合并后删除
- 远端分支：待合并后删除
- 工作树：待合并后移除

## 验证证据

- 命令：`python -m pytest ai-module/tests/test_hazard_create_queue.py -q`
  - 结果：`36 passed in 0.69s`
- 命令：`python -m pytest -q ai-module/tests --ignore=ai-module/tests/test_memory_store.py`
  - 结果：`1192 passed, 3 skipped, 6 subtests passed in 30.83s`
- GitHub Actions（同提交 `4af7734`）：
  - push 事件 `CI Pipeline` `51770944884`：全绿（Java Unit & Testcontainers IT、Python Offline Deterministic Suite、Frontend Build & Test 全通过）。
  - PR 事件 `CI Pipeline` `51770983131`：Python / Frontend / Docs / GitGuardian 通过；Java job 连续 3 次在既有 `HazardCreateFaultInjectionIT.f2RetriesExhaustedPublishesFailedWithTraceAndRoutesToDlq` 等待 10s 超时失败，属于 `.workflow/project-status.md` 已记录的 MQ 时序偶发问题，与本改动无关。
- 证据路径：本文件、`.workflow/task-contracts/2026-12-25-relay-claim-one.md`

## 审查结论

- 审查方式：只读验证子代理（agent 01a2acbf-9213-7f41-8060-6d68afefadf8）
- 结论：Ready，无 Critical / Important / Minor 问题
- 发现的问题：无
- 已修复的问题：无
- 剩余风险：新增部分领取用例以 monkeypatch 模拟 `_claim` 结果，未覆盖真实 MySQL 并发竞争；`_claim` 既有 SQL 路径由原单测覆盖，真实并发语义不变。

## 未完成或后续

- 推送并创建 PR，等待 CI 与合并。
- 合并后删除本地/远端分支与临时工作树。

## 停止条件检查

- [x] 验收标准全部有证据。
- [x] 没有范围外改动。
- [x] 项目状态已更新。
