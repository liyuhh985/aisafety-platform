# 任务契约：修复 HazardServiceImpl 分布式锁生命周期与事务边界

- 状态：已批准（2026-12-03）
- 创建时间：2026-12-03
- 计划基线：基于 `codex/hazard-create-ai-idempotency`（`08d6636`）拉出独立干净工作树分支 `codex/hazard-lock-transaction-boundary`（不污染当前工作树）

## 目标

修复 `HazardServiceImpl.create` 与 `HazardServiceImpl.createAi` 中“分布式锁在 `@Transactional` 事务提交前提前释放”及“传入固定 10s 租期关闭 Redisson Watchdog 自动续期”的两个真实并发隐患，使锁严格包住整个数据库事务并启用 Watchdog 续期，同时补齐对应单测与 Testcontainers 真容器并发验证。

## 验收标准

- [ ] `HazardServiceImpl.create` 与 `HazardServiceImpl.createAi` 改为“先获取分布式锁 → 再开启并提交数据库事务 → 事务完成后再 `finally` 释放锁”，且通过 Spring 代理/编程式事务真实生效（绝不使用同类自调用绕过事务）。
- [ ] 两处加锁从 `lock.tryLock(3, 10, TimeUnit.SECONDS)` 改为 `lock.tryLock(3, TimeUnit.SECONDS)`（启用 Redisson Watchdog 自动续期）。
- [ ] 保留 `create()` 原有针对受检异常的等价回滚语义与 `createAi()` 原有 `requestIdLookup`（`REQUIRES_NEW` 独立回查）及已有旧构造函数兼容性。
- [ ] 补齐单元测试验证：解锁顺序严格晚于事务执行/提交，且调用 2 参数 `tryLock(waitTime, TimeUnit)`（Watchdog 模式）。
- [ ] 新增 Testcontainers（MySQL 8 + Redis 7）并发集成测试：TDD 先复现“锁早于事务提交释放导致第二线程读到未提交状态”的 RED 现象，修复后验证并发串行一致性 GREEN，且原有 188 项 Java 单测与全部 `*IT` 无回归。
- [ ] 经只读验证子代理审校与验收（含推送分支后 GitHub Actions CI 绿灯），并写入完成报告与更新 `.workflow/project-status.md`。

## 本次不做什么

- 不修改 RabbitMQ 消息协议、回执格式、Outbox 表结构或 `RequestReconciler`。
- 不修改全局 MySQL 隔离级别，不修改全局 Redisson 配置参数。
- 不将 `2B`（Prompt Injection / Faithfulness Lab）或前端/Python 代码混入本次提交。
- 不修改测试配置、禁用检查或放宽断言来伪装通过。

## 约束

- 遵循 `modes/coding.md` 与 `task-kickoff`：在用户明确批准本契约前，不修改任何业务源码。
- 在独立干净 git worktree 分支施工，严禁影响当前 `codex/provider-resilience` 工作树状态。
- 遵循 TDD：先写能暴露“锁早于提交释放”的失败测试（RED），再做最小生产修改（GREEN）。
- 验证阶段默认使用只读验证子代理并结合 GitHub Actions 云端 Docker Runner 实测全部 `*IT`。

## 停止条件

- 上述所有验收标准均具备可核查的代码、测试和 CI 日志证据。
- Java 单元测试、Testcontainers `*IT` 与 Python 离线回归套件全部通过，无范围外代码改动。
- 已生成完成报告并同步更新 `.workflow/project-status.md`。

## 验证方式

- 命令（本机 Java 单测）：`mvn -B test`
- 命令（云端 GitHub Actions CI 全栈）：推送 `codex/hazard-lock-transaction-boundary` 触发 `.github/workflows/ci.yml`（运行 `mvn -B verify` 含 MySQL/Redis/RabbitMQ 真容器 `*IT` 与 Python 离线套件）
- 预期结果：先记录 TDD RED 证据；最终所有 Java 单测（含新增锁边界单测）、全部 `*IT` 与 Python 离线套件全绿通过。
- 证据路径：`.workflow/evidence/2026-12-03-hazard-lock-transaction-boundary-report.md`

## 审批

请明确回复以下之一：

- `批准契约`：按上述范围创建独立工作树分支开始 TDD 实施。
- `修改契约：<内容>`：调整范围、基线分支或验收标准。
- `拒绝契约`：暂不实施。
