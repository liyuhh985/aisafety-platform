# Testcontainers F2 Spy 桩稳定性修复报告

## 完成情况

- 目标：修复 `HazardCreateFaultInjectionIT.f2` 偶发未进入 3 次重试的问题。
- 根因：`HazardCreateFaultInjectionIT` 与同 JVM 其他 `@SpringBootTest` 类共享默认队列及 Spring 测试上下文；在失败日志中，f2 的 `doThrow` 未稳定生效，真实 `hazardService.createAi` 直接成功并写入 `hazard_id=18`，随后等待 3 次调用超时。另外前序用例对 `@SpyBean` 的调用/桩状态会残留到下一个用例。
- 改动：
  - `HazardCreateFaultInjectionIT` 的 `@SpringBootTest` 指定独立队列：`hazard.create.request.q.injection-it`、`hazard.create.dlq.injection-it`、`hazard.create.result.q.injection-it`；
  - `warmUpCreateConsumer()` 开始时对 `hazardService` 执行 `Mockito.reset`，保证每个用例前 SpyBean 桩与调用记录干净。
- 完成时间：2026-12-25

## 分支与工作树

- 基线：`origin/main@9ffd00c6d4dd784fd7219a9674abeba822a3b0f9`
- 任务分支：`codex/fix-f2-spy-stub`
- PR：待创建后补充
- 合并 commit：待补充
- 本地分支：待合并后删除
- 远端分支：待合并后删除

## 验证证据

- 本地命令：`./mvnw -B -DskipTests test -pl safety-web -am`
  - 结果：`BUILD SUCCESS`
- CI 结果：待推送后补充
- 证据路径：本文件、`.workflow/task-contracts/2026-12-25-f2-spy-stub.md`

## 审查结论

- 审查方式：待只读审查
- 结论：待补充

## 未完成或后续

- 推送分支、创建 PR、等待 CI 验证。

## 停止条件检查

- [ ] CI Java job 全绿。
- [ ] 只读审查 Ready。
- [ ] 项目状态已更新。
