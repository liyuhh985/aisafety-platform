# 学习会话记录

- 日期：2026-12-03
- 主题：2A - MySQL 1213 死锁机制与 Redisson 分布式锁/Watchdog 与 `@Transactional` 事务边界
- 本次类型：新内容

## 本次目标

1. 结合项目压测 `100 并发 19 条 MySQL 1213` 事实，掌握纯粹 `INSERT` 触发 InnoDB 死锁的 S 锁/Gap 锁/插入意向锁环路与 `RC/RR` 差异。
2. 剖析 `HazardServiceImpl.create` 与 `createAi` 中“锁在 `@Transactional` 内提前释放”及“固定 10s 租期关闭 Watchdog”的并发风险。
3. 掌握正确解法（`TransactionTemplate` / 独立 Bean 让锁包住事务，严禁同类自调用）与“锁降碰撞、约束保底线”的分工原则。

## 学习与练习

- 核心讲解：
  - 环路一（唯一索引冲突等待 X 锁转兼容 S 锁后同步升级插入意向锁死锁）与环路二（Gap Lock 兼容 + 插入意向锁互斥死锁），及 `SHOW ENGINE INNODB STATUS` 排查。
  - Spring AOP 事务提交在方法返回之后，`finally` 解锁发生在提交之前导致跨事务读不到未提交数据及缓存脏回填风险。
  - Redisson Watchdog 默认 30s 每 10s 自动续期原理，传正数 `leaseTime` 关闭续期的后果。
- 示例：直接对照 `HazardServiceImpl.java` L95-L241 及压测报告 `docs/evidence/2026-10-11-hazard-create-mq-load.md` L190-L197。
- 主动回忆或练习：完成 Step 1～2 共 4 题推演与架构选型（含辨析 `RC` 对两种死锁的不同影响、识别同类自调用失效、`TransactionTemplate` 正解及锁与唯一约束的职责分工）。

## 掌握证据

- 验证方式：原理讲解后的 4 道针对性架构与锁机制辨析题。
- 结果：综合 **90 分（已掌握）**——准确区分 `RC` 下唯一键 S 锁死锁仍存而 Gap 死锁减少；敏锐抓出 `this.doCreateInTx()` 绕过 AOP 代理并选出 `TransactionTemplate` 正解；给出“锁防同时做、约束防写坏”的本质总结。
- 仍需补强：口述 Watchdog 失效的两个具体极端反例（超 30s Full GC 假死、Redis 主从异步切换丢锁）；当前实现已落在独立分支 `2f9bfb4` 并通过 CI，但尚未合入 `main`。

## 状态更新

- 当前状态：已掌握
- 已掌握的要点：见 `E:\MyProjects\personal-workflow\state\learning-progress.md` 对应条目。
- 未掌握的要点：Watchdog 极端失效反例巩固；实现分支 Ready 但尚未合并，Watchdog 跨 30s 长时续期未压测。

## 下次起点

- 下一次学习内容：审校合并 `codex/hazard-lock-transaction-boundary @ 2f9bfb4`；随后进入 `2B（Prompt Injection 多层防御 + RAG 生成忠实度 Faithfulness 评测框架）`。
- 下一次复习日期：2026-12-07

## 工程实现补充（2026-12-03）

- 最终分支：`codex/hazard-lock-transaction-boundary @ 2f9bfb4`。
- 修复：锁外层 + 独立 `REQUIRES_NEW` 事务 + Watchdog 2 参 `tryLock`；事务提交后失效缓存再解锁。
- 验证：本地 192 单测；云端 Run #47140569146 双栈全绿（192 单测 + 12 真容器 *IT + 1158 Python passed），独立复审 Ready。
- 边界：尚未合入 main；Watchdog 跨默认 30s 的长时容器续期未压测。
