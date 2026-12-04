# 完成报告：修复 HazardServiceImpl 分布式锁生命周期与事务边界

## 完成情况

- 目标：将 `HazardServiceImpl.create` 与 `HazardServiceImpl.createAi` 改为“锁严格包裹独立 Spring 事务代理”，并将 `lock.tryLock(3, 10, TimeUnit.SECONDS)` 改为启用 Redisson Watchdog 自动续期的 `lock.tryLock(3, TimeUnit.SECONDS)`，补齐单测与 Testcontainers 真容器并发测试。
- 改动（工作树 `E:\java\newProject-worktrees\hazard-lock-tx-boundary`，分支 `codex/hazard-lock-transaction-boundary`，基线 `codex/hazard-create-ai-idempotency` `08d6636`，提交 `810bec4..2f9bfb4`）：
  - 新增 `safety-service/src/main/java/com/safety/service/service/support/HazardCreateTransactionRunner.java`：独立 Spring `@Service` Bean，以 `@Transactional(propagation = Propagation.REQUIRES_NEW, rollbackFor = Exception.class)` 承接建单事务，保证即使外层调用方未来存在事务也严格独立提交并在释锁前落库。
  - 修改 `safety-service/src/main/java/com/safety/service/service/impl/HazardServiceImpl.java`：移除 `create()` 与 `createAi()` 方法级 `@Transactional`；提取 `executeWithUserCreateLock()` 统一获取 Watchdog 锁（`tryLock(3, TimeUnit.SECONDS)`）→ 经 `HazardCreateTransactionRunner` 提交事务 → 提交后仅在新建成功时刷新详情/列表缓存 → 外层 `finally` 解锁；保留 `createAi()` 无事务 `requestId` 幂等预检、`REQUIRES_NEW` 唯一键回查及旧 7 参构造器兼容。
  - 新增 `safety-service/src/test/java/com/safety/service/service/impl/HazardServiceLockBoundaryTest.java`（4 项单测：含 2 参 Watchdog 锁调用顺序校验、失败释锁校验及 `Propagation.REQUIRES_NEW` + `rollbackFor = Exception.class` 元注解断言）与更新 `HazardServiceImplCacheTest.java` 旧 stub。
  - 新增 `safety-web/src/test/java/com/safety/web/integration/HazardLockTransactionBoundaryIT.java`（3 项 Testcontainers MySQL 8 + Redis 7 并发与独立事务验证：`create` 与 `createAi` 均采用 `Executors.newFixedThreadPool(2)` 真双线程并发等锁与 `selectByRequestId` / 门闩探针；外层 `TransactionTemplate` 开启活跃事务并主动 `setRollbackOnly()` 回滚时验证独立连接可见性与持久化）。
- 完成时间：2026-12-03

## 验证证据

- TDD RED 证据：
  - 锁与 Watchdog 阶段：本地 `HazardServiceLockBoundaryTest` 失败（Errors: 2），云端 Run `#47131008032`（`810bec4`）暴露未启用 Watchdog（104 tests, Errors: 2）。
  - 独立事务传播返工阶段：新增 `transactionRunnerRequiresNewIndependentTransactionAndRollbacksOnCheckedException` 本地实跑 FAIL（`expected: <REQUIRES_NEW> but was: <REQUIRED>`）。
- 最终 GREEN 本地命令：`E:\develop\apache-maven-3.9.4-bin\apache-maven-3.9.4\bin\mvn.cmd -f E:\java\newProject-worktrees\hazard-lock-tx-boundary\pom.xml -B test`
  - 退出码：`0`（`BUILD SUCCESS`）；`safety-service` 106 项 + `safety-web` 86 项 = **192 项 Java 单测全通过**。
- 最终 GREEN 云端 CI：GitHub Actions Run `#47140569146`（`2f9bfb41216baa428fc9e01fe3e18b98a3f24589`，`conclusion=success`）
  - `Java Unit & Testcontainers IT`：Surefire `192` 单测全过 + Failsafe **`12` 项真容器 `*IT` 全过**（`HazardCreateFaultInjectionIT` 3、`HazardLockTransactionBoundaryIT` 3、`HazardCreateAiConcurrencyIT` 5、`OutboxFencingIT` 1）。
  - `Python Offline Deterministic Suite`：**`1158 passed, 3 skipped, 6 subtests passed in 37.52s`**。
- 证据路径：
  - 任务契约：`E:\java\newProject\.workflow\task-contracts\2026-12-03-hazard-lock-transaction-boundary.md`
  - 云端 CI：`https://github.com/liyuhh985/aisafety-platform/actions/runs/47140569146`

## 审查结论

- 审查方式：首次审校提出 2 项 Important 问题（`REQUIRED` 传播级与单线程池/单请求 `createAi` 并发缺陷）及 Watchdog 30s 边界；修复为 `2f9bfb4` 后，由独立只读验证子代理（会话 `1f31a369-e7d1-4541-adf9-9b97ba579ac9`）核查 `git diff --stat 08d6636..2f9bfb4`、代码实现、本机 Surefire 报告与云端 Run `#47140569146` 日志。
- 结论：**Ready**（两项 Important 返工与全部技术验收标准 PASS，工作树完全干净，无范围外修改）。
- 发现并记录的范围外新发现（本次按契约未越界修改）：`FileAssetService.register(...)` 未对实体设置 `visibility` 默认值，在无列默认值的 MySQL `tb_file_asset`（`NOT NULL`）上直接调用会触发 SQL 约束异常；已另记入 `.workflow/project-status.md` 待后续按需评估。
- 剩余边界（诚实保留）：
  1. 本机 Windows 无 Docker，`*IT` 均由 GitHub Actions Ubuntu Docker Runner 实测；
  2. Watchdog 自动续期仅验证了调用 2 参 `lock.tryLock(3, TimeUnit.SECONDS)`（未调用 3 参固定租期重载）及锁持有至 `beforeCommit` 释放，**未进行跨越 Redisson 默认 30s `lockWatchdogTimeout` 的长时容器续期压测**，面试与文档表述须严守此边界；
  3. `HazardLockTransactionBoundaryIT.BeforeCommitGate` 使用静态字段门控（当前 Failsafe 顺序执行无干扰，若将来改同 JVM 并行需改按 `userId` 隔离）。

## 未完成或后续

- 待审校后将分支 `codex/hazard-lock-transaction-boundary`（已包含 `codex/hazard-create-ai-idempotency` 与 `codex/provider-resilience`）合入 `main`。
- 将上述真实并发修复与 `Run #47140569146` / `#46911404238` 证据同步入双端面试八股题库，并做好周五（`2026-12-04`）口述演练。

## 停止条件检查

- [x] 验收标准全部有证据。
- [x] 没有范围外改动。
- [x] 项目状态已更新。
- [x] 下一步动作已记录。
