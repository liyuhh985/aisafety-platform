# 学习会话记录

- 日期：2026-11-30 至 2026-12-01
- 主题：Testcontainers 真实容器集成测试 + 故障注入矩阵 + GitHub Actions CI
- 本次类型：新内容（独立技术进阶轨）

## 本次目标

1. 理解现有 188 个 Mockito 单元测试与 H2 内存库在 MySQL 约束/隔离级别及 RabbitMQ 死信拓扑上的盲区。
2. 设计覆盖建单唯一索引并发冲突、RabbitMQ 重试耗尽进 DLQ/失败回执、毒丸消息与 `claim_version` 租约保护的故障注入矩阵。
3. 掌握在本地 Windows 无 Docker 条件下通过 `Surefire(*Test)` / `Failsafe(*IT)` 分层与 `GitHub Actions CI` 防脆设计的机制。

## 学习与练习

- 核心讲解：Step 1（Mock 盲区对比）、Step 2（Testcontainers 随机端口 / Ryuk / `@DynamicPropertySource` / 共享静态基类与 F1~F4 故障注入）、Step 3（Maven 双生命周期分层与 `ubuntu-latest` CI 双 Job 设计及 Flaky Test 隔离）。
- 示例：基于项目内 `HazardCreateConsumerTest.java`、`RabbitConfig.java` 和 `HazardServiceImpl.java` L150-221 进行代码级对照讲解。
- 主动回忆或练习：完成 3 轮递进问答与代码陷阱推导。

## 掌握证据

- 验证方式：分步机制问答与真实代码事务边界推导。
- 结果：
  1. Step 1 准确列举 MyBatis XML SQL/唯一索引/RR 可见性与 RabbitMQ 真实死信拓扑两类 Mock 盲区；
  2. Step 2 独立推导出 `HazardServiceImpl.createAi` 同事务下先读后插撞唯一键再回查在 RR 快照读下仍可能返回 `null`；
  3. Step 3 准确阐述 `*Test`（`mvn test`）与 `*IT`（`mvn verify`）分层及 CI 排除 `test_memory_store.py` 与外网大模型调用防假红的原因。
- 工程实现已完成：CI YAML、Failsafe、Testcontainers 与 F1~F3/vector F4 已落地，Run #46585157668 双作业全绿。仍需补强：90 秒闭卷口述验收；resource_cleanup F4 与 RR 回查边界属于后续独立任务。

## 状态更新

- 当前状态：待复习（理论与工程实现通过，待 90 秒口述验收）
- 已掌握的要点：Testcontainers 原理、F1~F3 与 vector F4 故障矩阵实现、RR 并发回查陷阱、Surefire/Failsafe 分层、CI 防 Flaky 设计，以及真实 GitHub Runner 全绿证据。
- 未掌握的要点：90 秒脱稿口述尚未完成；resource_cleanup F4 与 `HazardServiceImpl.createAi` RR 回查边界保留为后续修复项。

## 下次起点

- 下一次学习内容：2026-12-04 进行 90 秒闭卷口述；工程证据见 `.workflow/evidence/2026-12-01-ci-testcontainers-report.md` 与 GitHub Actions Run #46585157668。
- 下一次复习日期：2026-12-04
