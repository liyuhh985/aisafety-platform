# 学习会话记录

- 日期：2026-12-01
- 主题：Resilience4j Retry 与 CircuitBreaker 的切面内外顺序
- 本次类型：继续未掌握内容（技术进阶进行中）

## 本次目标

1. 用直观语言区分 Retry 与 CircuitBreaker 的职责。
2. 理解为什么默认结构是 `Retry(CircuitBreaker(RPC))`，即 Retry 在外、CircuitBreaker 在内。
3. 识别 CircuitBreaker 打开后抛出 `CallNotPermittedException` 时，Retry 不应盲目继续重试的边界。

## 学习与练习

- 核心讲解：Retry 负责“失败后再试”，CircuitBreaker 负责“连续失败后暂时停止调用”；Retry 在外时，每一次重试都会经过 CircuitBreaker，熔断器能按每次真实远程尝试记录失败。
- 示例：正确结构 `Retry -> CircuitBreaker -> RPC`；错误结构 `CircuitBreaker -> Retry -> RPC`。错误结构下熔断器只看到内部 Retry 的最终聚合结果，可能低估失败次数并延迟打开。
- 主动回忆或练习：待用户回答“Retry 3 次、CircuitBreaker 最小样本 3 次时，两种顺序分别让熔断器看到几次失败，以及 `CallNotPermittedException` 应如何处理”。

## 掌握证据

- 验证方式：等待用户用自己的话复述或完成上述故障场景判断。
- 结果：本轮尚未收集到独立掌握证据，状态不升级。
- 仍需补强：`CallNotPermittedException` 忽略策略；不同版本或自定义切面顺序需以配置和测试为准。

## 状态更新

- 当前状态：学习中
- 已掌握的要点：尚未判定；仅完成讲解。
- 未掌握的要点：Retry/CircuitBreaker 顺序对熔断样本计数的影响；熔断打开后的异常重试边界。

## 下次起点

- 下一次学习内容：先完成本轮场景题并确认顺序理解，再进入 Resilience4j 工程实现、测试证据和面试口述。
- 下一次复习日期：2026-12-02
## 追加场景确认（2026-12-01）

- 用户主动提问：Retry 在外、CircuitBreaker 在内，但 Retry 把所有 Exception 都纳入重试，`maxAttempts=3`、每次等待 2 秒；CircuitBreaker 已 OPEN 时，新请求会怎样。
- 讲解结论：同步调用链下，3 次尝试都被 `CallNotPermittedException` 秒拒，2 次等待共约 4 秒，真实上游调用 0 次；Tomcat 工作线程被无意义占用，熔断器的 fast-fail 被 Retry 变成 slow-fail。
- 掌握证据：仍待用户用自己的话复述该线程生命周期和修复策略后才能升级状态。

## 追加综合场景（2026-12-01）

- SSE 部分输出：模型已向用户吐出内容后，外层 Retry 不能静默重放整个生成请求；首 token 前可透明重试/降级，首 token 后只能显式报错并由前端丢弃旧输出后重新发起。
- 架构选型：选择方案 B 的方向。Java 的 8 工作线程 + 32 队列负责本地并发与背压；Python 供应商适配层按 provider 维护独立熔断与 Failover。方案 A 的全局 Java 注解既无法覆盖 `SseEmitter` 返回后的后台流任务，也会混合 provider、错误类型和取消事件，且可能与 Python 重试叠加。
- 掌握证据：仍待用户完成复述或场景判断；当前不升级为已掌握。

## 面试表达补充（2026-12-01）

- 核心答法：不是不能挂 Java 注解，而是当前 `AiService` 的 SSE 方法返回 `SseEmitter` 后，真正流读取在 8 工作线程 + 32 队列的后台任务中执行，Java AOP 无法覆盖后台失败；同时 Java 只能看到聚合流，无法按 opendesign/mimo、401/402/429/断流等故障域独立熔断。Provider 级熔断应靠近真实失败边界放 Python，Java 保留有界线程池做本地背压并负责 SSE 错误事件与指标。
- 边界：若未来 provider 调用全部收敛为 Java 内单一同步客户端，才可考虑把熔断迁到 Java；当前多供应商流式架构不适用全局 Java 注解。
- 掌握证据：仍待用户用自己的话完成 60～90 秒复述。
