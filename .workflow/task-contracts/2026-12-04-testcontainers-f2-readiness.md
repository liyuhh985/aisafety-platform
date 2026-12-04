# Testcontainers f2 稳定性修复任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@8178a7e`
- 任务分支：`codex/fix-testcontainers-flaky-f2`
- 工作树：`E:\java\newProject`
- 合并后清理：删除本地和远端分支

## 目标

修复 `HazardCreateFaultInjectionIT.f2` 在 Rabbit listener 未完全启动时发送消息导致的偶发 zero interactions。

## 验收标准

- [x] 测试前等待所有 listener container running。
- [x] 目标队列 `consumerCount > 0` 后才 purge 和发送。
- [x] 等待上限 15 秒，超时给出明确错误。
- [x] 测试代码编译通过。
- [x] GitHub Actions 连续通过。

## 本次不做什么

- 不改变生产消费逻辑。
- 不放宽重试次数或 FAILED/DLQ 断言。

## 约束

- 只修改测试准备逻辑。
- 不修改 workflow 或跳过 IT。

## 验证方式

- 命令：`mvnw -B -DskipTests test`
- 命令：GitHub Actions Java Unit & Testcontainers IT
- 证据路径：`.workflow/evidence/2026-12-04-testcontainers-f2-readiness.md`
