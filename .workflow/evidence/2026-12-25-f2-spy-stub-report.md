# Testcontainers F2 Spy 桩稳定性修复报告

## 完成情况

- 目标：修复 `HazardCreateFaultInjectionIT.f2` 偶发未进入 3 次重试的问题。
- 根因：`HazardCreateFaultInjectionIT` 与同 JVM 其他 `@SpringBootTest` 类共享默认 MQ topology/队列；在失败日志中，f2 的 `doThrow` 未稳定生效，真实 `hazardService.createAi` 直接成功并写入 `hazard_id=18`，随后等待 3 次调用超时。PR #75 首轮只隔离 queue 后，仍因 exchange/routing-key 共享导致消息扇出到多个队列，出现 SUCCESS/FAILED 回执混入，进一步确认必须隔离整组 topology；同时每个用例前重置 `@SpyBean` 状态。
- 改动：
  - `HazardCreateFaultInjectionIT` 的 `@SpringBootTest` 隔离整组 MQ topology：exchange `hazard.create.exchange.injection-it`、DLX `hazard.create.dlx.injection-it`、queue `hazard.create.request.q.injection-it`、routing-key `hazard.create.requested.injection-it`、dlq `hazard.create.dlq.injection-it`、result-queue `hazard.create.result.q.injection-it`、result-routing-key `hazard.create.result.injection-it`；
  - `warmUpCreateConsumer()` 开始时对 `hazardService` 执行 `Mockito.reset`，保证每个用例前 SpyBean 桩与调用记录干净。
- 完成时间：2026-12-25

## 分支与工作树

- 基线：`origin/main@9ffd00c6d4dd784fd7219a9674abeba822a3b0f9`
- 任务分支：`codex/fix-f2-spy-stub`
- PR：https://github.com/liyuhh985/aisafety-platform/pull/75（commit `d24b48f`）
- 合并 commit：`64d21db5c768f2c003e5128f9173c3562517253b`（PR #75）
- 本地分支：已删除
- 远端分支：已删除

## 验证证据

- 本地命令：`./mvnw -B -DskipTests test -pl safety-web -am`
  - 结果：`BUILD SUCCESS`
- CI 结果（commit `d24b48f`）：PR 事件 `51776821075` 与 push 事件 `51776815770` 全部通过，`Java Unit & Testcontainers IT` 分别 1m19s / 1m40s 通过。
- 证据路径：本文件、`.workflow/task-contracts/2026-12-25-f2-spy-stub.md`

## 审查结论

- 审查方式：只读审查子代理
- 结论：Ready，无 Critical / Important / Minor 问题
- 发现的问题：无
- 已修复的问题：无
- 剩余风险：隔离依赖 topology 名称保持唯一；Mockito reset 会清除 warm-up 前的共享桩（当前用例无此依赖）；两个 CI run 通过不能绝对证明无偶发。

## 未完成或后续

- 无。

## 停止条件检查

- [x] CI Java job 全绿。
- [x] 只读审查 Ready。
- [x] 项目状态已更新。
