package com.safety.web.integration;

import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.dto.HazardDTO;
import com.safety.pojo.entity.FileAsset;
import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.FileAssetService;
import com.safety.service.service.HazardService;
import com.safety.web.SafetyApplication;
import org.junit.jupiter.api.Test;
import org.redisson.api.RLock;
import org.redisson.api.RedissonClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 真实 MySQL 8 + Redis 7 容器下的分布式锁与事务边界并发测试。
 *
 * <p>验证：create 与 createAi 的 Redisson 分布式锁必须包裹整个数据库事务，
 * 在事务提交完成前绝不提前释放，从而防止并发请求读到未提交状态。
 */
@SpringBootTest(classes = SafetyApplication.class)
@Import(HazardLockTransactionBoundaryIT.BeforeCommitPauseConfiguration.class)
@TestPropertySource(properties = "spring.rabbitmq.listener.simple.auto-startup=false")
class HazardLockTransactionBoundaryIT extends AbstractContainerSupport {

    private static final AtomicLong USER_ID_SEQ = new AtomicLong(950000L);

    @Autowired
    private HazardService hazardService;

    @Autowired
    private FileAssetService fileAssetService;

    @Autowired
    private RedissonClient redissonClient;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    void createHoldsDistributedLockUntilTransactionCommitCompletes() throws Exception {
        long userId = USER_ID_SEQ.incrementAndGet();
        FileAsset asset = fileAssetService.register(
                userId, "hazards/lock-test-" + userId + ".jpg", "test.jpg", "image/jpeg", 1024L);

        BeforeCommitGate gate = BeforeCommitGate.arm(userId);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            HazardDTO firstDto = new HazardDTO();
            firstDto.setFileId(asset.getId());
            firstDto.setCategoryList(List.of("fire/fire_lane_blocked"));
            firstDto.setDescription("第一个并发建单请求");

            Future<?> firstFuture = executor.submit(() -> hazardService.create(userId, firstDto));
            assertTrue(gate.awaitBeforeCommit(10, TimeUnit.SECONDS),
                    "first transaction should reach beforeCommit");

            // 此时第一笔事务尚未 COMMIT：同一 userId 的分布式锁必须依然被第一线程持有
            RLock probeLock = redissonClient.getLock(RedisConstant.KEY_PREFIX + "lock:hazard:create:" + userId);
            boolean acquiredByOtherBeforeCommit = probeLock.tryLock(0, TimeUnit.SECONDS);
            if (acquiredByOtherBeforeCommit) {
                probeLock.unlock();
            }
            assertFalse(acquiredByOtherBeforeCommit,
                    "distributed lock must NOT be released before DB transaction commits");

            // 启动第二个并发建单请求共用同一张 TEMP 图片：必须等待第一笔事务完全提交后才拿到锁并看到 ATTACHED(409)
            HazardDTO secondDto = new HazardDTO();
            secondDto.setFileId(asset.getId());
            secondDto.setCategoryList(List.of("fire/fire_lane_blocked"));
            secondDto.setDescription("第二个并发抢同一图片请求");
            Future<BusinessException> secondFuture = executor.submit(() ->
                    assertThrows(BusinessException.class, () -> hazardService.create(userId, secondDto)));

            // 等短暂窗口确认第二个线程不会在第一笔提交前抢跑失败；随后放行第一笔事务提交
            Thread.sleep(200L);
            assertFalse(secondFuture.isDone(),
                    "second request should block on lock until first transaction commits");

            gate.releaseCommit();
            assertNotNull(firstFuture.get(10, TimeUnit.SECONDS));

            BusinessException secondEx = secondFuture.get(10, TimeUnit.SECONDS);
            assertEquals(409, secondEx.getCode());

            Integer count = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM tb_hazard WHERE user_id = ?", Integer.class, userId);
            assertEquals(1, count);
        } finally {
            gate.releaseCommit();
            BeforeCommitGate.clear();
            executor.shutdownNow();
        }
    }

    @Test
    void createAiHoldsDistributedLockUntilTransactionCommitCompletes() throws Exception {
        long userId = USER_ID_SEQ.incrementAndGet();
        String requestId = "req-it-lock-" + UUID.randomUUID().toString().substring(0, 8);
        BeforeCommitGate gate = BeforeCommitGate.arm(userId);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            AiHazardDTO dto = new AiHazardDTO();
            dto.setRequestId(requestId);
            dto.setUserId(userId);
            dto.setCategory("fire/fire_lane_blocked");
            dto.setCategoryList(List.of("fire/fire_lane_blocked"));
            dto.setDescription("AI 建单锁提交边界测试");

            Future<?> future = executor.submit(() -> hazardService.createAi(dto));
            assertTrue(gate.awaitBeforeCommit(10, TimeUnit.SECONDS),
                    "createAi transaction should reach beforeCommit");

            RLock probeLock = redissonClient.getLock(RedisConstant.KEY_PREFIX + "lock:hazard:create:" + userId);
            boolean acquiredBeforeCommit = probeLock.tryLock(0, TimeUnit.SECONDS);
            if (acquiredBeforeCommit) {
                probeLock.unlock();
            }
            assertFalse(acquiredBeforeCommit,
                    "createAi must hold distributed lock until DB transaction commits");

            gate.releaseCommit();
            assertNotNull(future.get(10, TimeUnit.SECONDS));
        } finally {
            gate.releaseCommit();
            BeforeCommitGate.clear();
            executor.shutdownNow();
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class BeforeCommitPauseConfiguration {

        @Bean
        static BeanPostProcessor hazardMapperCommitPausePostProcessor() {
            return new BeanPostProcessor() {
                @Override
                public Object postProcessAfterInitialization(Object bean, String beanName) {
                    if (!(bean instanceof HazardMapper mapper)) {
                        return bean;
                    }
                    return Proxy.newProxyInstance(
                            HazardMapper.class.getClassLoader(),
                            new Class<?>[]{HazardMapper.class},
                            new InsertGateHandler(mapper));
                }
            };
        }
    }

    static final class BeforeCommitGate {
        private static volatile Long targetUserId;
        private static volatile BeforeCommitGate activeGate;
        private final CountDownLatch enteredBeforeCommit = new CountDownLatch(1);
        private final CountDownLatch releaseCommitLatch = new CountDownLatch(1);

        static BeforeCommitGate arm(long userId) {
            BeforeCommitGate gate = new BeforeCommitGate();
            targetUserId = userId;
            activeGate = gate;
            return gate;
        }

        static void clear() {
            targetUserId = null;
            activeGate = null;
        }

        static void registerIfTarget(Long userId) {
            BeforeCommitGate gate = activeGate;
            Long expected = targetUserId;
            if (gate == null || expected == null || !expected.equals(userId)) {
                return;
            }
            if (!TransactionSynchronizationManager.isSynchronizationActive()) {
                return;
            }
            // 单次测试仅阻塞第一笔成功插入的事务，避免影响后续请求
            targetUserId = null;
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void beforeCommit(boolean readOnly) {
                    gate.enteredBeforeCommit.countDown();
                    try {
                        gate.releaseCommitLatch.await(10, TimeUnit.SECONDS);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });
        }

        boolean awaitBeforeCommit(long timeout, TimeUnit unit) throws InterruptedException {
            return enteredBeforeCommit.await(timeout, unit);
        }

        void releaseCommit() {
            releaseCommitLatch.countDown();
        }
    }

    private static final class InsertGateHandler implements InvocationHandler {
        private final HazardMapper delegate;

        InsertGateHandler(HazardMapper delegate) {
            this.delegate = delegate;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            if ("insert".equals(method.getName()) && args != null && args.length == 1 && args[0] instanceof Hazard h) {
                BeforeCommitGate.registerIfTarget(h.getUserId());
            }
            try {
                return method.invoke(delegate, args);
            } catch (InvocationTargetException e) {
                throw e.getTargetException();
            }
        }
    }
}
