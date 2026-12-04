# 学习会话记录

- 日期：2026-12-01
- 主题：Testcontainers + CI 复习验收 & 模型调用韧性（方向 1：Resilience4j 熔断、防雪崩与 Provider Adapter 路由）
- 本次类型：复习 + 新内容

## 本次目标

1. 对 `Testcontainers + GitHub Actions CI` 与 `TraceId` 进行闭卷口述补测，补齐环境差异实例与 AMQP headers 口径。
2. 掌握 `Resilience4j` 熔断器三态状态机、滑动窗口/慢调用、Retry 与 CircuitBreaker 包络顺序及防雪崩推算。
3. 掌握大模型场景错误码分级、SSE 首 Token 重试边界、Token 预算与 Java/Python 分层演进选型。

## 学习与练习

- 核心讲解：
  - 结合 `AiService.java`（`8+32` 线程池 + `180s` 读超时）与 `mimo_client.py`（`120s` 超时 + `401/402/403` 上抛）算清慢调用占死线程池的雪崩账。
  - Resilience4j 三态转换、`COUNT_BASED`/`TIME_BASED`、`minimumNumberOfCalls`、`slowCallRateThreshold`、`ignoreExceptions`。
  - 默认切面顺序 `Retry -> CircuitBreaker -> RateLimiter -> TimeLimiter -> Bulkhead`，推导顺序放反导致的流量放大与隐藏故障，及忘记忽略 `CallNotPermittedException` 导致的 4s 慢失败。
  - LLM 错误码分级（`401/402/403` 切备、`429` 退避+Jitter、`5xx` 首 Token 前重试）、Token 预算与 Java/Python 分层架构。
- 示例：对照主项目 Java `AiService` 与 Python `_PROVIDERS` 比较全局熔断方案 A 与按供应商隔离方案 B 的误杀风险与异常保真度。
- 主动回忆或练习：完成热身复测 2 题 + 换场景补测 2 题 + Step 1～3 共 6 个情境推导与架构分层图设计。

## 掌握证据

- 验证方式：闭卷问答、雪崩期望请求数/失败率算式推演、SSE 重试边界判断与自主绘制 Java/Python 分层韧性架构图。
- 结果：
  - `Testcontainers + CI` 复习验收从 76 分补齐至 **85 分**（已掌握，12-04 抽查脱稿串联）。
  - `模型调用韧性（方向 1）` 综合 **88 分**（已掌握）：准确推导出误熔断、慢请求锁死、顺序放反流量放大（21.6% 隐藏率）、忘记 ignore 导致 4s 慢失败、SSE 首 Token 后禁止静默重放，并独立写出分层架构图。
- 仍需补强：周五模拟面试中脱离文本做 90 秒连贯口述；如后续决定在 Python `mimo_client.py` 落地最小单供应商熔断与 Failover，需先按 `task-kickoff` 立契约再施工（当前未写入主项目）。

## 状态更新

- 当前状态：已掌握
- 已掌握的要点：见 `E:\MyProjects\personal-workflow\state\learning-progress.md` 对应条目。
- 未掌握的要点：90 秒脱稿口述连贯度待周五模拟巩固；主项目暂未工程实现该模块（严禁夸大为已上线）。

## 下次起点

- 下一次学习内容：
  - 每日主线轨（2026-12-02）：先两题复测 `UNKNOWN/FAILED/SUCCEEDED_RECONCILED` 映射与 `rollbackFor`，然后进入 MySQL、Redis、缓存与限流 + SQL/EXPLAIN + 算法。
  - 技术进阶轨待学（方向 2）：`P2 模型推理认知`（Prefill/Decode、KV Cache、TTFT/TPOT、Continuous Batching/PagedAttention）。
- 下一次复习日期：2026-12-04（Testcontainers/CI & TraceId 脱稿巩固）；2026-12-05（模型调用韧性复习）。
