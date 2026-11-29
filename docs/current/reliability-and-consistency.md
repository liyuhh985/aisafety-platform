# 可靠性与最终一致性

> 状态：current
> 最后核对：2026-11-26
> 事实来源：`ai-module/tools/hazard_create_queue.py`、`hazard_create_worker.py`、`HazardCreateConsumer.java`、`HazardCreateResultPublisher.java`、`VectorDeleteOutboxWorker.java`、`ResourceCleanupWorker.java`、相关 Mapper 与测试。

## 1. 三类 Outbox

| 类型 | 业务触发 | 本地事务/表 | 外部副作用 | 幂等边界 |
|---|---|---|---|---|
| AI 建单 | 用户确认建单 | Python 同事务写 `ai_hazard_create_request` + `ai_hazard_create_outbox` | Relay 发 RabbitMQ；Java 写 `tb_hazard` | `request_id` + `tb_hazard.request_id` 唯一索引 + 回查回执 |
| 向量删除 | Java 删除法规/案例/知识 | Java 写 `tb_vector_sync_outbox` | 调 Python 内部接口删除 Milvus 向量 | 删除操作幂等 + `doc_id` + claim version |
| 对象清理 | 删除报告后清理 MinIO 对象 | Java 写 `tb_resource_cleanup_outbox` | MinIO `removeObject` | 删除操作幂等 + bucket/objectKey + claim version |

共同目标：先把“待执行意图”持久化，再执行不能与本地事务原子提交的外部副作用。

## 2. AI 建单链路

```text
用户确认
 -> 校验 request_id 与 checkpoint 一致
 -> Python 事务：request=PENDING + outbox=PENDING
 -> commit
 -> 返回 accepted(request_id)
 -> Relay：PENDING/RETRY -> PUBLISHING -> PUBLISHED
 -> RabbitMQ hazard.create
 -> Java 消费：先查，再依赖唯一索引插入 tb_hazard
 -> Java 工单事务提交后发送成功回执
 -> RabbitMQ hazard.create.result.q
 -> Python ResultConsumer：request=SUCCESS + hazardId
 -> 前端按 requestId 轮询
```

### 状态

`request`：

```text
PENDING -> PUBLISHED -> SUCCESS
                    \-> FAILED（重试耗尽/确认失败）
```

`outbox`：

```text
PENDING -> PUBLISHING -> PUBLISHED
                   \-> RETRY -> PUBLISHING
                   \-> FAILED
```

### 关键正确性

- 先提交 request + outbox，再返回 accepted；不能先回 accepted。
- `request_id` 在报告后的确认卡片阶段预生成并写 checkpoint，前端必须原样回传。
- 重复确认按 request 主键回查；并发冲突由主键兜底并回查赢家。
- Java 先查是快速路径，唯一索引是并发正确性边界。
- 唯一键冲突后必须回查已有工单并补发相同 `hazardId` 的回执。
- 成功回执只能在 Java 工单事务提交之后发送。
- 回执发送失败不能吞异常；MQ 重试后靠幂等避免重复建单。
- RabbitMQ 是至少一次投递；业务通过幂等 + 对账实现“恰好一次效果”。

## 3. 对账

`RequestReconciler` 扫描超过阈值的 `PENDING/PUBLISHED` request：

- Java 已有工单：补 `SUCCESS + hazardId`。
- Java 确认无工单且 outbox 仍有重试余量：outbox 改 `RETRY`，request 回 `PENDING`。
- Java 查询失败/网络异常：本轮跳过，不能误判失败。
- outbox FAILED 或重试耗尽：request 才转 `FAILED`。

对账负责“状态不确定时查真相”，MQ 负责“消息投递与消费重试”，职责不能混在一起。

## 4. Claim fencing：向量删除与对象清理

两者使用同构模式：

```text
可领取：PENDING/RETRY 且 next_retry_time <= now
      或 PROCESSING 且 locked_at < now - 5min
claim：status=PROCESSING + claim_version=claim_version+1
完成/重试/失败：WHERE status=PROCESSING AND claim_version=当前版本
```

`claim_version` 是 fencing token：

- A 领取后版本 0 -> 1。
- A 卡住超过 5 分钟，B 可重新领取，版本 1 -> 2。
- A 恢复后拿旧版本 1 回写，影响 0 行，不能覆盖 B。
- 只靠 `status=PROCESSING` 不能区分“当前拥有者”和“已过期的前任”。

重试采用 `30s × 2^n`，上限 1 小时；当前上限 10 次，到顶转 FAILED 并保留 `last_error`。

## 5. 失败窗口

| 崩溃/失败点 | 收敛方式 |
|---|---|
| request/outbox 事务前 | 没有 accepted，用户可重试 |
| 事务提交后、Relay 前 | outbox 仍在，Relay 后续扫描 |
| MQ 投递成功但 Relay 状态更新失败 | outbox 可重复投递，Java 幂等 |
| Java 未建单 | MQ 重试 / DLQ / Reconciler |
| Java 已建单但回执发送失败 | MQ 重试，回查后补发回执 |
| Python 未收到回执 | ResultConsumer 重试 / Reconciler 查询 Java |
| 向量/对象已删但标记成功失败 | 任务再次执行，删除操作幂等 |
| Worker 卡死 | stale lease 后重新 claim，旧版本写入失败 |

## 6. 容量证据与边界

压测只覆盖“入队 -> RabbitMQ -> Java 落库 -> 回执 -> Python 终态”，不包含 LLM 报告生成。

| 组 | 结果 |
|---|---|
| 10 并发 / 100 单 | p95 5.527s，正确性通过 |
| 50 并发 / 500 单 | p95 9.062s，0 重复 / 0 丢单 / DLQ=0 |
| 100 并发 / 1000 单 | 19 条 MySQL 1213 死锁；p95 20.586s，当前 2 vCPU 环境边界 |
| 200 并发 / 2000 单 | 极端参考，不用于容量承诺 |

证据：`docs/evidence/2026-10-11-hazard-create-mq-load.md`。

## 7. 已知边界与后续方向

- Hazard Outbox 的 Relay 与 Java worker 模式并不完全相同；不要把两类实现混成一套状态机。
- 当前 Python worker 按单实例设计；多实例需要任务分片、公平性、心跳和饥饿监控。
- 当前对账只保证最终状态，不是实时强一致。
- 可观测性还需要把 requestId、trace、各跳耗时和队列 age 打通。
- 后续可评估 CDC/Debezium，但不能用它替代业务幂等和对账。
