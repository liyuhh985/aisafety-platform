# Testcontainers f2 稳定性修复证据

- 日期：2026-12-04
- 基线：`origin/main@8178a7e`
- 任务分支：`codex/fix-testcontainers-flaky-f2`

## 根因

`HazardCreateFaultInjectionIT` 在 Spring 上下文启动后立即发送消息；Rabbit listener container 异步启动，目标队列可能尚未有消费者，导致消息未被消费，`verify(... times(3))` 出现 zero interactions。

## 修复

`@BeforeEach` 先等待：

- 所有 `RabbitListenerEndpointRegistry` listener container `isRunning()`。
- `hazard.create.queue` 的 `consumerCount > 0`。

满足后先发送一条真实 warm-up 消息并等待 SUCCESS 回执，确认 broker→consumer→service→reply 全链路已活，再 purge 队列并执行测试。等待上限 15 秒。

## 本地验证

- `mvnw -B -DskipTests test`：`BUILD SUCCESS`，测试代码编译通过。
