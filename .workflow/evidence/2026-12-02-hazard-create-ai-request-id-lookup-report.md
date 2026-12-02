# AI 建单 requestId 并发回查修复报告

## 完成情况

- 目标：修复 `HazardServiceImpl.createAi` 捕获唯一索引冲突后，在原 RR 事务/MyBatis Session 回查仍可能得到 `null` 的边界。
- 分支：`codex/hazard-create-ai-idempotency`
- 基线：`a0cffa1f4a811a2b4f95cee06f36ac83534a4b04`
- 修复 HEAD：`1c94e2f22638cd02aab31cedeb96d7e2313ec52e`
- 提交：
  - `92009a4` docs: define hazard AI idempotency concurrency fix
  - `d4c4b84` test: reproduce concurrent hazard create idempotency gap
  - `f639da0` test: use real mapper proxy for concurrency barrier
  - `a769d9d` fix: read committed hazard request in new transaction
  - `1c94e2f` test: assert both concurrent initial lookups miss
- 完成时间：2026-12-02

## 根因

- 两个并发事务都在首次 `selectByRequestId` 时查不到记录。
- 赢家事务插入并提交；输家插入触发 `uk_tb_hazard_request_id` 唯一索引冲突。
- 输家仍在原 RR 事务中回查，consistent read 继续使用首次查询建立的快照，因此仍得到 `null`。
- 原来的回查位于同一 MyBatis Session 内，不能提供跨事务的可见性；最终异常被重新抛出，触发无意义重试。

## 修复

- 新增 `HazardRequestIdLookup` 独立 Spring Bean。
- 回查方法使用 `@Transactional(propagation = REQUIRES_NEW, readOnly = true)`，由 Spring 代理开启新事务和新的 MyBatis SqlSession。
- `HazardServiceImpl.createAi` 捕获 `DuplicateKeyException` 后只调用该独立 Bean 回查已提交记录。
- 保持外层事务与 MySQL 默认 RR 不变；未修改 MQ、回执、重试、DLQ、唯一索引或 Redisson 锁。

## 并发回归测试

- 新增 `HazardCreateAiConcurrencyIT`，使用 Testcontainers MySQL 8。
- 测试开始先断言该随机 `requestId` 在数据库中不存在。
- 测试通过测试专用 `BeanPostProcessor` 代理真实 `HazardMapper`，在两次首次 `selectByRequestId` 都真实完成并断言结果为 `null` 后，才通过 `CyclicBarrier` 放行插入。
- 两个线程使用相同 `requestId` 并发调用 `createAi`。
- 使用 `@RepeatedTest(5)` 验证稳定性。
- 断言两个请求返回相同 `hazardId`，且 `tb_hazard` 中该 `request_id` 的 count 为 `1`。

## 验证证据

| 验证 | 结果 | 证据 |
|---|---|---|
| 本机 Testcontainers | 无法执行：当前会话无 Docker/Podman | 本地环境日志：`.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-local-no-docker.log` |
| 真实容器 RED | 5/5 并发 repetition 均因 `uk_tb_hazard_request_id` 的 `DuplicateKeyException` 失败 | GitHub Actions Run `46902977387`；日志：`.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-red.log` |
| 本机 Java 单测 | `mvn -B test` 退出码 0；51 个 Surefire XML 合计 188 tests、0 failures、0 errors | 本地 Maven 输出与 `target/surefire-reports` |
| 真实容器 GREEN | Java 单测 `BUILD SUCCESS`；Failsafe 9 tests、0 failures、0 errors；新增并发 IT 5/5 通过 | GitHub Actions Run `46908098110`；日志：`.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-green.log` |
| Python 回归 | `1158 passed, 3 skipped, 6 subtests passed` | GitHub Actions Run `46908098110` |
| 收尾文档 CI | 双作业绿色 | GitHub Actions Runs `46909364577` / `46910444858` |
| 差异检查 | `git diff --check` 退出码 0 | 本分支 `a0cffa1..1c94e2f` |

- RED 日志 SHA256：`8DE669CEF43C07A74F8BA11E3AD34A0078CBD3845A25DF2846C93A01606A89C7`
- GREEN 日志 SHA256：`3E620B7E0FF7E64C5FC78D83B58A3F61D329E5939DCFB078F65575468B601AE3`
- 本地无 Docker 日志 SHA256：`CCDBDDE1B34B5D282B6B0876E757894CAF38986EBDA4135B6EFB817C8B00ACD4`

## 审查记录

- 第一轮只读审查未发现生产代码或测试执行缺陷；结论为 Not Ready，唯一阻塞是报告、项目状态和决定记录尚未提交，工作树不干净。
- 第一轮建议的测试加固已落地：测试预查数据库为空，并在并发屏障内直接断言两次首次查询均为 `null`。
- 第二轮只读复检结论：Ready。上一轮唯一阻塞已关闭，工作树干净；测试加固有效，未引入假绿路径，未发现新的 Critical/Important 问题。
- 第二轮审查确认代码/测试 CI Run `46908098110` 与收尾文档 Runs `46909364577` / `46910444858` 均为双作业绿色。

## 范围检查

- 未修改构建配置、测试选择器或失败阈值。
- 未修改 RabbitMQ 协议、回执语义、重试次数、DLQ 策略或唯一索引。
- 未调整全局数据库隔离级别。
- 新增测试以真实 MySQL 唯一索引和真实 Spring 事务验证业务行为；测试代理只用于制造并发查询屏障。

## 剩余风险与后续

- 本次未修复 Redisson 创建锁的生命周期：`create` 与 `createAi` 都在 `finally` 中释放锁，而 `@Transactional` 代理在方法返回后才提交事务；同时 `tryLock(3, 10, ...)` 使用固定 10 秒租期。该问题需单独立项评估。
- 本机没有 Docker/Podman，真实 Testcontainers 验证由 GitHub Actions Runner 完成；日志已固化，CI Run 可复核。
- `REQUIRES_NEW` 在高冲突并发下会额外占用一个数据库连接；若线程数接近连接池上限，需要关注连接池容量和冲突频率。