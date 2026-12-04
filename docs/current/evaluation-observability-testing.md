# 评估、可观测性、测试与容量

> 状态：current
> 最后核对：2026-11-29
> 事实来源：视觉评估报告、语义伪标签报告、压测文档、Actuator/Prometheus、worker 指标、测试目录。

## 1. 视觉诊断集（已完成实验）

| 项 | 事实 |
|---|---|
| 数据 | 160 张，80 正 / 80 负；test 40 / 40；8 大类各 5 正 |
| 标签 | MiMo + GLM 双模型共识伪标签，不是人工 gold |
| 一致性 | 大类 Kappa 0.808 |
| Baseline | Recall 95.0%、Precision 76.0%、FPR 30.0%、F1 84.4%、Critical Miss 5.0% |
| Final | Recall 92.5%、Precision 92.5%、FPR 7.5%、F1 92.5%、Critical Miss 7.5% |
| 决策 | Final 关键漏报恶化，未通过预注册安全门槛，保留 baseline |

不能声称：人工标注、生产准确率、线上误报率、完整生产级评估。

## 2. 槽位语义复核评估

`qv-pseudo-v1`：

- Overall agreement：`0.7436`
- Cohen's Kappa：`0.5149`
- `quality_gate_passed = false`
- 运行时默认 `SLOT_EVIDENCE_MODE=shadow`

结论：伪标签一致性不足，不能把该实验当运行时准确率或生产验证。运行时语义复核的实现是一套真实代码，但质量门禁尚未通过。

## 3. RAG 检索评估（2026-11-29 实机只读复测）

本次通过 SSH 在云主机本机执行同一哈希代码，MySQL 与 Milvus 均使用回环地址，未使用 mock 或 MySQL fallback。

数据规模：

- 当前案例 231 条；
- 正样本查询 64 条（33 小类 × 2 种问法）；
- 负样本查询 10 条；
- 小类覆盖 33/33；
- 总耗时 54.1 秒。

| 场景 | Hit@5 | MRR | P@5 | P@ret | Recall@5 | 大类Hit@5 | 平均返回 | 关键词命中 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 槽位空 | 1.000 | 0.878 | 0.744 | 0.837 | 0.545 | 1.000 | 4.5 | 64/64 |
| 槽位有值 | 1.000 | 0.875 | 0.700 | 0.787 | 0.521 | 1.000 | 4.5 | 64/64 |
| 槽位有值(schema键) | 1.000 | 0.875 | 0.669 | 0.749 | 0.499 | 1.000 | 4.4 | 64/64 |

负样本 EmptyRate：`1.00`；三种场景均无 MISS、无仅命中大类；每种场景有 14/64 条查询的首个正确结果位于第 2～4 位。

结论：

- 当前召回不是主要瓶颈，Top-5 已覆盖正确结果；
- 主要可测机会是首位排序不稳定，而不是 chunking；
- 当前案例是短文本，记录级索引是合理设计；
- `Recall@5` 受“每个小类相关案例数”限制，其设计上限为 0.739，不能直接拿 1.0 当目标；
- 历史基线关键词 `0/64` 属于旧评测口径，当前实机为 `64/64`；
- 旧 fixture 与当前 slot schema 有 17/32 key 不一致，但 schema键场景已正确生成检索串；
- rerank 可以作为后续受控实验，但必须比较 MRR、Top-1 改善、P95 延迟和成本；当前尚未接入。

证据：[2026-11-29 检索基线复测](../evidence/2026-11-29-retrieval-baseline-refresh.md)。

## 4. 建单链路压测

范围：入队 -> Relay -> RabbitMQ -> Java 落库 -> 回执 -> Python 终态；不含 LLM 报告生成。

| 组 | 结果 |
|---|---|
| 50 / 500 | p95 9.062s，0 duplicate，0 lost，DLQ=0 |
| 100 / 1000 | 19 条提交阶段 MySQL 1213；p95 20.586s |
| 200 / 2000 | 极端参考，不作为验收目标 |

结论：当前环境可讲“50 并发 / 500 单达到目标”，不能讲“系统支持任意 100+ 并发”或生产 SLA。

## 5. Java 指标

Actuator/Prometheus 暴露：

- `hazard_create_consume_success_total`
- `hazard_create_consume_failure_total`
- `hazard_create_result_publish_success_total`
- `hazard_create_result_publish_failure_total`

健康检查：`/actuator/health`、`/actuator/metrics`、`/actuator/prometheus`。

## 6. Python worker 指标

`MetricsReporter` 每 60 秒输出：

- request 各状态计数
- outbox 各状态计数
- stuck 数量

这是日志指标，不是 Prometheus exporter。

## 7. 告警与 Runbook

- Java 消费失败持续增长：查 DLQ、日志、requestId。
- 回执发布失败：查 RabbitMQ 连接、队列和 Java listener。
- stuck 持续增长：查 Reconciler、Java 内部查询、DLQ。
- outbox FAILED：人工处理并保留 `last_error`。
- worker 不在：先拉起再查 crash 原因。
- `hazard-mq-watchdog.sh` 负责 worker 存活和卡单/DLQ 告警。

## 8. 测试现状

- Java：47 个测试源文件，覆盖认证、安全、限流、工单状态、文件、MQ、向量同步、清理 worker。
- Python：85 个测试文件，覆盖图状态、槽位、Skill、检索、语义复核、取消、评测冻结。
- 已有单元/集成/契约/压测证据。
- 已接入 GitHub Actions CI；Java 使用 Surefire 单测 + Failsafe/Testcontainers IT，Python 使用离线确定性回归。
- 部分测试是历史大文件，后续需要按现行文档和模块重新分组。

## 9. 还需要补的观测能力

- 统一 `trace_id/turn_id/request_id`。
- LangGraph 节点耗时与当前节点。
- 模型、Prompt、Token、重试、降级和成本。
- 检索分数、改写次数、证据校验状态。
- Java/Python/MQ/工单状态的一条完整 trace。
- Python 指标接入 Prometheus/时序库。
- 质量抽样、用户反馈、漂移监控。

## 10. 工程缺口

- CI 已落地，但仍需扩展 resource_cleanup F4 与真实业务链路观测。
- Testcontainers 已覆盖真实 MySQL/RabbitMQ/Redis 的 F1~F3 与 vector F4；resource_cleanup F4 尚未覆盖。
- 无 OpenTelemetry 跨语言 trace。
- 无多实例 Agent/worker 一致性验证。
- 无人工 gold 评估闭环。
