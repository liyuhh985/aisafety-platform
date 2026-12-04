# 任务契约：修复 AI 建单唯一索引冲突后的同事务回查边界

- 状态：已批准（2026-12-02）
- 创建时间：2026-12-02
- 分支基线：`codex/provider-resilience`（当前工作树已有其他未提交状态，实施时需隔离/保留）

## 目标

修复 `HazardServiceImpl.createAi` 捕获 `DuplicateKeyException` 后仍在原事务回查 `selectByRequestId` 的不一致读边界：将“读取已提交 requestId 记录”抽离到独立 Bean 的 `REQUIRES_NEW` 事务中，并用真实 MySQL 8 并发 `*IT` 验证两个并发建单请求最终返回同一 hazardId，且库中只有一条记录。

## 验收标准

- [ ] 并发测试在修复前可稳定失败，失败原因为唯一索引冲突后原事务回查仍得到 `null`，而不是测试搭建/线程错误。
- [ ] 修复后两个并发 `createAi` 请求均成功返回同一个 `hazardId`，`tb_hazard` 中相同 `request_id` 只有一行。
- [ ] 回查读取使用独立 Spring Bean 的 `REQUIRES_NEW` 事务，不依赖同类自调用或原事务快照。
- [ ] 新增真实并发 `*IT` 基于 Testcontainers MySQL 8；不使用 mock 替代 MySQL 唯一索引与事务隔离行为。
- [ ] 既有 Java 单测及全部 Testcontainers `*IT` 通过。
- [ ] 只读验证子代理给出 Ready/Not Ready 结论、关键失败与证据路径。
- [ ] 完成报告、项目状态和下一步动作已更新。

## 本次不做什么

- 不修改 RabbitMQ 消息协议、回执语义、重试次数、DLQ 策略或唯一索引。
- 不调整全局数据库隔离级别。
- 不在本次重做 Redisson 创建锁的生命周期；已发现的“锁释放早于事务提交/固定 10 秒租期”问题单独记录、单独确认。
- 不顺手重构与 `createAi` 幂等回查无关的缓存、状态流转或前端代码。
- 不通过放宽测试、关闭检查或修改构建配置来获得通过。

## 约束

- 遵循 TDD：先提交/运行能稳定复现的并发失败测试，再写最小生产修复。
- 复用现有 MySQL 8 + RabbitMQ 3.13 + Redis 7 共享 Testcontainers 基类。
- 保持 MySQL 默认 RR 配置；修复必须兼容原事务快照读与 MyBatis 一级缓存。
- `REQUIRES_NEW` 必须由 Spring 代理生效，不能用同类内自调用伪装事务边界。
- 不修改无关文件；当前工作树已有未提交改动，实施前必须确认并隔离到专用 `codex/` 分支。
- 不改变既有 `createAi` 的对外返回类型与 MQ 成功回执格式。

## 停止条件

- 上述验收标准全部有可复核证据。
- 并发 `*IT`、Java 单测和全部 `*IT` 通过。
- 只读验证子代理结论为 Ready。
- 完成报告已落盘，项目状态与下一动作已更新，且无范围外代码改动。

## 验证方式

- RED 证据：先运行新增并发 `*IT`，记录其因回查 `null`/异常失败的关键错误。
- 定向 GREEN：运行新增并发 `*IT`，预期两个请求返回同一 ID 且 count=1。
- Java 单测：`mvn -B test`
- 全量容器 IT：`mvn -B verify`
- 预期结果：全部通过；F1～F4 既有测试不回归。
- 证据路径：`.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-report.md`

## 审批

请明确回复以下之一：

- `批准契约`：按上述范围开始 TDD 修复。
- `修改契约：<内容>`：调整范围或验收标准。
- `拒绝契约`：暂不实施。