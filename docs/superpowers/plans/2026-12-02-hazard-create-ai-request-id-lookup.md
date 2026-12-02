# Hazard AI 建单幂等回查并发修复 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复 `HazardServiceImpl.createAi` 在唯一索引冲突后于原 RR 事务/MyBatis Session 回查仍得到 `null` 的边界，使并发重复消息稳定返回同一个已提交工单。

**Architecture:** 保持外层 `createAi` 与 MySQL 默认 RR 隔离不变；把“读取已提交 requestId 工单”抽成独立 Spring Bean，由 Spring 代理以 `REQUIRES_NEW` 开启新事务和新 SqlSession，从而绕过原 RR 快照及原 MyBatis Session 状态（包括一级缓存）。用 Testcontainers MySQL 8 和两线程屏障构造“双方首次查询都为 null”的真实并发窗口。

**Tech Stack:** Java 21、Spring Boot 3.3.5、Spring Transaction、MyBatis-Plus 3.5.7、MySQL 8、JUnit 5、Mockito、Testcontainers 1.21.4、Maven Failsafe。

## Global Constraints

- 分支必须使用 `codex/` 前缀，且从当前已推送 HEAD `a0cffa1` 隔离创建。
- 不修改全局数据库隔离级别；外层事务保持 MySQL 默认 RR。
- `REQUIRES_NEW` 必须由独立 Spring Bean 代理生效，禁止同类自调用。
- 不修改 MQ 协议、回执语义、重试次数、DLQ 策略、唯一索引或 Redisson 锁生命周期。
- 不通过 mock MySQL 唯一索引/事务隔离来替代真实并发验证。
- 先观察新增并发测试因现有 bug 失败，再写最小生产修复。
- 不修改无关文件；当前 `E:\java\newProject` 有未提交文档，实施必须在独立 worktree 内进行。

---

### Task 0: 建立隔离工作树并记录基线

**Files:**
- Create: `E:\java\newProject-worktrees\hazard-create-ai-idempotency`
- Copy: `.workflow/task-contracts/2026-12-02-hazard-create-ai-request-id-lookup.md`
- Copy: `docs/superpowers/plans/2026-12-02-hazard-create-ai-request-id-lookup.md`

**Interfaces:**
- Consumes: 当前已提交基线 `a0cffa1`。
- Produces: 分支 `codex/hazard-create-ai-idempotency`，后续所有修改只在该分支进行。

- [x] **Step 1: 验证目标路径和分支尚不存在**

```powershell
$worktree = 'E:\java\newProject-worktrees\hazard-create-ai-idempotency'
$branch = 'codex/hazard-create-ai-idempotency'
if (Test-Path -LiteralPath $worktree) { throw "Path already exists: $worktree" }
git show-ref --verify --quiet "refs/heads/$branch"
if ($LASTEXITCODE -eq 0) { throw "Branch already exists: $branch" }
Write-Output "worktree and branch are available"
```

Expected: 输出 `worktree and branch are available`。

- [x] **Step 2: 从已推送 HEAD 创建独立 worktree**

```powershell
git worktree add -b codex/hazard-create-ai-idempotency `
  E:\java\newProject-worktrees\hazard-create-ai-idempotency a0cffa1
```

Expected: Git 输出 `Preparing worktree` 或等价成功信息，退出码为 0。

- [x] **Step 3: 复制本次契约和计划，不复制其他未提交改动**

```powershell
$target = 'E:\java\newProject-worktrees\hazard-create-ai-idempotency'
Copy-Item -LiteralPath '.workflow\task-contracts\2026-12-02-hazard-create-ai-request-id-lookup.md' `
  -Destination (Join-Path $target '.workflow\task-contracts')
Copy-Item -LiteralPath 'docs\superpowers\plans\2026-12-02-hazard-create-ai-request-id-lookup.md' `
  -Destination (Join-Path $target 'docs\superpowers\plans')
```

Expected: 两个目标文件存在，其他未提交修改不进入 worktree。

- [x] **Step 4: 记录隔离基线**

```powershell
Set-Location 'E:\java\newProject-worktrees\hazard-create-ai-idempotency'
git status --short --branch
git rev-parse HEAD
```

Expected: 分支为 `codex/hazard-create-ai-idempotency`，HEAD 为 `a0cffa1...`，仅有契约和计划两个未跟踪文件。

- [x] **Step 5: 提交任务文档基线**

```powershell
git add .workflow/task-contracts/2026-12-02-hazard-create-ai-request-id-lookup.md `
  docs/superpowers/plans/2026-12-02-hazard-create-ai-request-id-lookup.md
git commit -m "docs: define hazard AI idempotency concurrency fix"
```

Expected: 提交成功，工作树干净。

---

### Task 1: 写真实并发 IT 并观察 RED

**Files:**
- Create: `safety-web/src/test/java/com/safety/web/integration/HazardCreateAiConcurrencyIT.java`
- Evidence: `.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-red.log`

**Interfaces:**
- Consumes: `HazardService.createAi(AiHazardDTO)`、`HazardMapper.selectByRequestId(String)`、`AbstractContainerSupport`。
- Produces: 可重复运行的并发回归测试；在现有代码上必须失败。

- [x] **Step 1: 创建并发 IT，强制双方首个查询都完成后才进入插入**

```java
package com.safety.web.integration;

import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.vo.HazardVO;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.HazardService;
import com.safety.web.SafetyApplication;
import org.junit.jupiter.api.RepeatedTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

@SpringBootTest(classes = SafetyApplication.class)
@Import(HazardCreateAiConcurrencyIT.MapperReadBarrierConfiguration.class)
class HazardCreateAiConcurrencyIT extends AbstractContainerSupport {

    @Autowired
    private HazardService hazardService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @RepeatedTest(5)
    void concurrentCreateAiReturnsWinnerAfterBothInitialReadsMiss() throws Exception {
        String requestId = "req-it-ai-concurrent-" + UUID.randomUUID().toString().substring(0, 8);
        Integer existingRows = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM tb_hazard WHERE request_id = ?",
                Integer.class,
                requestId);
        assertEquals(0, existingRows,
                "requestId must be unused before the concurrency test");
        MapperReadBarrier.configure(requestId);

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Callable<HazardVO> concurrentCreate =
                    () -> hazardService.createAi(dto(requestId));
            Future<HazardVO> first = executor.submit(concurrentCreate);
            Future<HazardVO> second = executor.submit(concurrentCreate);

            HazardVO firstResult = first.get(15, TimeUnit.SECONDS);
            HazardVO secondResult = second.get(15, TimeUnit.SECONDS);

            assertNotNull(firstResult);
            assertNotNull(secondResult);
            assertEquals(firstResult.getId(), secondResult.getId(),
                    "duplicate requestId must resolve to the same hazard");
            Integer persistedRows = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM tb_hazard WHERE request_id = ?",
                    Integer.class,
                    requestId);
            assertEquals(1, persistedRows,
                    "unique requestId must produce exactly one hazard row");
        } finally {
            MapperReadBarrier.clear();
            executor.shutdownNow();
        }
    }

    private AiHazardDTO dto(String requestId) {
        AiHazardDTO dto = new AiHazardDTO();
        dto.setRequestId(requestId);
        dto.setUserId(1L);
        dto.setCategory("fire/fire_lane_blocked");
        dto.setCategoryList(java.util.List.of("fire/fire_lane_blocked"));
        dto.setDescription("并发唯一索引回查测试");
        dto.setAddress("测试地址");
        return dto;
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class MapperReadBarrierConfiguration {

        @Bean
        static BeanPostProcessor hazardMapperReadBarrierPostProcessor() {
            return new BeanPostProcessor() {
                @Override
                public Object postProcessAfterInitialization(Object bean, String beanName) {
                    if (!(bean instanceof HazardMapper mapper)) {
                        return bean;
                    }
                    return Proxy.newProxyInstance(
                            HazardMapper.class.getClassLoader(),
                            new Class<?>[]{HazardMapper.class},
                            new BarrierInvocationHandler(mapper));
                }
            };
        }
    }

    static final class MapperReadBarrier {

        private static volatile String requestId;
        private static volatile CyclicBarrier bothReadsCompleted;
        private static final AtomicInteger matchingReads = new AtomicInteger();

        private MapperReadBarrier() {
        }

        static void configure(String expectedRequestId) {
            requestId = expectedRequestId;
            bothReadsCompleted = new CyclicBarrier(2);
            matchingReads.set(0);
        }

        static void clear() {
            requestId = null;
            bothReadsCompleted = null;
            matchingReads.set(0);
        }

        static void awaitAfterMatchingRead(Method method, Object[] args, Object result)
                throws Exception {
            String expectedRequestId = requestId;
            CyclicBarrier barrier = bothReadsCompleted;
            if (expectedRequestId == null || barrier == null
                    || !"selectByRequestId".equals(method.getName())
                    || args == null || args.length != 1
                    || !expectedRequestId.equals(args[0])) {
                return;
            }
            if (matchingReads.incrementAndGet() <= 2) {
                assertNull(result,
                        "both initial requestId lookups must miss before any insert");
                barrier.await(10, TimeUnit.SECONDS);
            }
        }
    }

    private static final class BarrierInvocationHandler implements InvocationHandler {

        private final HazardMapper target;

        private BarrierInvocationHandler(HazardMapper target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            if (method.getDeclaringClass() == Object.class) {
                return method.invoke(target, args);
            }
            Object result;
            try {
                result = method.invoke(target, args);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
            MapperReadBarrier.awaitAfterMatchingRead(method, args, result);
            return result;
        }
    }
}
```

说明：测试先预查数据库为空；代理在真实 `selectByRequestId` 返回后先断言结果为 `null`，再等待两次首次 SELECT 都完成，才允许任一事务继续插入。

- [x] **Step 2: 运行定向 IT，预期 RED**

```powershell
$log = '.workflow\evidence\2026-12-02-hazard-create-ai-request-id-lookup-red.log'
New-Item -ItemType Directory -Force -Path '.workflow\evidence' | Out-Null
mvn -B -pl safety-web -am `
  '-Dit.test=HazardCreateAiConcurrencyIT' `
  '-Dfailsafe.failIfNoSpecifiedTests=false' verify 2>&1 | Tee-Object -FilePath $log
$exitCode = $LASTEXITCODE
Write-Output "MVN_EXIT_CODE=$exitCode"
```

Expected: 退出码非 0；至少一个 repetition 的 `Future.get` 抛出包含 `DuplicateKeyException` 的 `ExecutionException`，而不是 barrier 超时、SQL 语法错误或容器启动错误。

- [x] **Step 3: 确认失败归属**

```powershell
Select-String -LiteralPath '.workflow\evidence\2026-12-02-hazard-create-ai-request-id-lookup-red.log' `
  -Pattern 'DuplicateKeyException|ExecutionException|HazardCreateAiConcurrencyIT' `
  -Context 2,4
```

Expected: 日志能定位到 `createAi` 唯一索引冲突后回查失败；若失败仅为容器或测试搭建问题，停止并修正测试，不得进入生产修复。

- [x] **Step 4: 提交 RED 回归测试**

```powershell
git add safety-web/src/test/java/com/safety/web/integration/HazardCreateAiConcurrencyIT.java `
  .workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-red.log
git commit -m "test: reproduce concurrent hazard create idempotency gap"
```

Expected: 提交成功；该提交在独立分支上保持可追溯的 RED 证据。

---

### Task 2: 抽离 REQUIRES_NEW 已提交回查 Bean 并转 GREEN

**Files:**
- Create: `safety-service/src/main/java/com/safety/service/service/support/HazardRequestIdLookup.java`
- Modify: `safety-service/src/main/java/com/safety/service/service/impl/HazardServiceImpl.java:50-83`
- Modify: `safety-service/src/main/java/com/safety/service/service/impl/HazardServiceImpl.java:210-220`
- Modify: `safety-service/src/test/java/com/safety/service/service/impl/HazardServiceImplCacheTest.java:37-58`
- Modify: `safety-service/src/test/java/com/safety/service/service/impl/HazardStateTransitionTest.java:50-67`
- Modify: `safety-service/src/test/java/com/safety/service/service/impl/HazardWithdrawTest.java:45-62`

**Interfaces:**
- Consumes: `HazardMapper.selectByRequestId(String)`。
- Produces: `Hazard HazardRequestIdLookup.findByRequestId(String requestId)`；每次调用由 Spring 代理在 `REQUIRES_NEW` 事务中执行。

- [x] **Step 1: 新增独立回查 Bean**

```java
package com.safety.service.service.support;

import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * 在唯一索引冲突后读取已提交的 requestId 记录。
 *
 * <p>必须通过 Spring 代理调用，使 REQUIRES_NEW 创建独立事务和独立 MyBatis SqlSession，
 * 绕过外层 RR 快照与一级缓存。禁止在同类中自调用本方法。
 */
@Service
@RequiredArgsConstructor
public class HazardRequestIdLookup {

    private final HazardMapper hazardMapper;

    @Transactional(propagation = Propagation.REQUIRES_NEW, readOnly = true)
    public Hazard findByRequestId(String requestId) {
        return hazardMapper.selectByRequestId(requestId);
    }
}
```

- [x] **Step 2: 注入独立 Bean，并让冲突分支只走新事务回查**

在 `HazardServiceImpl` 中增加字段和构造参数：

```java
private final HazardRequestIdLookup requestIdLookup;
```

构造器改为单一注入构造器：

```java
@Autowired
public HazardServiceImpl(HazardMapper hazardMapper,
                         HazardActionMapper hazardActionMapper,
                         UserMapper userMapper,
                         StringRedisTemplate redisTemplate,
                         RedissonClient redissonClient,
                         FileAssetService fileAssetService,
                         HazardRequestIdLookup requestIdLookup) {
    this.hazardMapper = hazardMapper;
    this.hazardActionMapper = hazardActionMapper;
    this.userMapper = userMapper;
    this.redisTemplate = redisTemplate;
    this.redissonClient = redissonClient;
    this.fileAssetService = fileAssetService;
    this.requestIdLookup = requestIdLookup;
}
```

删除原有的 4 参数和 6 参数便利构造器，确保生产代码不可能拿到 `null` 回查依赖。

将冲突分支替换为：

```java
} catch (DuplicateKeyException e) {
    // 唯一索引已保证赢家提交；必须在新事务/新 SqlSession 中读取最新已提交记录。
    if (hasRequestId) {
        Hazard existing = requestIdLookup.findByRequestId(requestId);
        if (existing != null) {
            return toVO(existing);
        }
    }
    throw e;
}
```

- [x] **Step 3: 更新直接构造 service 的三处单测**

三个测试类都增加：

```java
import com.safety.service.service.support.HazardRequestIdLookup;

@Mock
private HazardRequestIdLookup requestIdLookup;
```

并改为七参数构造：

```java
service = new HazardServiceImpl(hazardMapper, hazardActionMapper, null,
        redisTemplate, redissonClient, null, requestIdLookup);
```

`HazardStateTransitionTest` 使用：

```java
service = new HazardServiceImpl(hazardMapper, hazardActionMapper, userMapper,
        redisTemplate, redissonClient, null, requestIdLookup);
```

`HazardWithdrawTest` 与 `HazardServiceImplCacheTest` 使用前一个七参数版本。

- [x] **Step 4: 运行定向 GREEN**

```powershell
mvn -B -pl safety-web -am `
  '-Dit.test=HazardCreateAiConcurrencyIT' `
  '-Dfailsafe.failIfNoSpecifiedTests=false' verify
```

Expected: `HazardCreateAiConcurrencyIT` 5 个 repetition 全部通过；无 `DuplicateKeyException` 泄漏到 `Future.get`；相同 requestId 的数据库记录数为 1。

- [x] **Step 5: 提交最小生产修复**

```powershell
git add safety-service/src/main/java/com/safety/service/service/support/HazardRequestIdLookup.java `
  safety-service/src/main/java/com/safety/service/service/impl/HazardServiceImpl.java `
  safety-service/src/test/java/com/safety/service/service/impl/HazardServiceImplCacheTest.java `
  safety-service/src/test/java/com/safety/service/service/impl/HazardStateTransitionTest.java `
  safety-service/src/test/java/com/safety/service/service/impl/HazardWithdrawTest.java
git commit -m "fix: read committed hazard request in new transaction"
```

Expected: 提交成功，差异仅包含本次事务回查修复及构造签名适配。

---

### Task 3: 全量回归与证据固化

**Files:**
- Create: `.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-report.md`
- Modify: `.workflow/project-status.md`
- Modify: `.workflow/decisions.md`

**Interfaces:**
- Consumes: Task 2 的绿色实现。
- Produces: 单测、全部 `*IT`、RED/GREEN 对照和审查结论的可复核证据。

- [x] **Step 1: 运行全部 Java 单测**

```powershell
mvn -B test
```

Expected: 退出码 0，Surefire 无失败/错误。

- [x] **Step 2: 运行全部 Java Testcontainers IT并记录 Green 日志**

```powershell
$greenLog = '.workflow\evidence\2026-12-02-hazard-create-ai-request-id-lookup-green.log'
mvn -B verify 2>&1 | Tee-Object -FilePath $greenLog
$exitCode = $LASTEXITCODE
Write-Output "MVN_EXIT_CODE=$exitCode"
if ($exitCode -ne 0) { throw 'full verify failed' }
```

Expected: `MVN_EXIT_CODE=0`；新增并发 IT 与既有 F1～F4 全部通过。

- [x] **Step 3: 写完成报告**

报告至少包含：

```markdown
# AI 建单 requestId 并发回查修复报告

## 根因

- 两个并发事务均在首次 `selectByRequestId` 时得到 `null`。
- 输家插入触发唯一索引冲突，但仍在原 RR 事务和原 MyBatis Session 中回查。
- 原 RR 事务的 consistent read 仍使用首次查询建立的快照，第二次查询继续返回 `null`，异常被重新抛出。

## 修复

- 新增 `HazardRequestIdLookup` 独立 Bean。
- 通过 `@Transactional(propagation = REQUIRES_NEW, readOnly = true)` 开启新事务和新 SqlSession。
- `createAi` 捕获唯一冲突后只调用该 Bean 回查已提交记录。

## 验证

- RED 命令、退出码、关键异常。
- GREEN 命令、退出码、5 次并发重复结果。
- 全量单测和全部 IT 结果。
- 只读审查结论与剩余风险。
```

- [x] **Step 4: 更新项目状态和决定**

在 `.workflow/project-status.md`：

- 从“待验证”移除本次代码走查待办。
- 增加修复提交、并发 IT 和全量验证证据路径。
- 单独保留“Redisson 锁释放早于事务提交/固定 10 秒租期”问题，标记为待单独立项，不宣称已解决。

在 `.workflow/decisions.md` 增加：

```markdown
## 2026-12-02 - 唯一冲突后的 requestId 回查使用新事务

- 决定：`createAi` 捕获 `DuplicateKeyException` 后，通过独立 Bean 的 `REQUIRES_NEW` 事务读取已提交记录。
- 原因：原 RR 事务的 consistent read 可能继续返回首次快照中的 `null`；原 MyBatis Session 也不能提供跨事务可见性。
- 放弃的选项：全局切换 READ_COMMITTED、同事务 `FOR UPDATE`、依赖 MQ 重试兜底。
- 影响范围：仅 AI 建单冲突回查路径。
- 后续复核条件：真实并发 `*IT`、全量单测和全部容器 IT 全绿。
```

- [x] **Step 5: 提交证据和状态**

```powershell
git add .workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-red.log `
  .workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-green.log `
  .workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-report.md `
  .workflow/project-status.md `
  .workflow/decisions.md
git commit -m "docs: record hazard AI idempotency concurrency evidence"
```

Expected: 提交成功，工作树干净。

---

### Task 4: 只读验证与范围审计

**Files:**
- Read only: Task 1～3 的全部改动。
- Evidence: 完成报告中的审查结论。

**Interfaces:**
- Consumes: 契约、计划、变更文件清单、RED/GREEN 日志、全量测试结果。
- Produces: Ready/Not Ready 结论、关键失败、验收项逐条检查和证据路径。

- [ ] **Step 1: 获取审查范围**

```powershell
$base = git rev-parse a0cffa1
$head = git rev-parse HEAD
git diff --stat $base $head
git diff --name-status $base $head
```

Expected: 变更只包含契约、计划、独立回查 Bean、`HazardServiceImpl`、三处构造签名适配测试、并发 IT 和证据文档。

- [ ] **Step 2: 交给只读验证子代理**

只读验证子代理必须检查：

- 并发 IT 是否真的让两次首次 SELECT 完成后才允许插入。
- 修复是否真的跨 Spring 代理进入 `REQUIRES_NEW`，而不是同类自调用。
- 冲突分支是否完全移除原 `hazardMapper.selectByRequestId` 回查。
- 是否保持外层 RR、MQ 和唯一索引不变。
- RED 是否因目标 bug 失败，GREEN 是否 5 次通过，全量构建是否通过。
- 是否误改无关文件或把锁生命周期问题混入本次提交。

- [ ] **Step 3: 处理审查结论**

Critical/Important 问题必须修复后重跑对应验证；只有审查结论为 Ready，且所有验收项有证据，才进入最终交付。

- [ ] **Step 4: 最终状态检查**

```powershell
git status --short --branch
git log --oneline --decorate -6
```

Expected: 工作树干净；分支为 `codex/hazard-create-ai-idempotency`；RED、GREEN、证据提交清晰可追溯。

---

## Self-Review

- 契约覆盖：并发 RED、REQUIRES_NEW 独立 Bean、真实 MySQL 8 IT、全量回归、只读审查、状态更新均有对应任务。
- 范围控制：未包含 Redisson 锁生命周期修复；该问题单独记录。
- 类型一致性：统一使用 `HazardRequestIdLookup.findByRequestId(String)`，返回 `Hazard`。
- 测试真实性：并发 IT 使用真实 MySQL 唯一索引和真实 Spring 事务，不以 mock 替代数据库行为；Mapper spy 只用于在两次首次 SELECT 后设置同步屏障。