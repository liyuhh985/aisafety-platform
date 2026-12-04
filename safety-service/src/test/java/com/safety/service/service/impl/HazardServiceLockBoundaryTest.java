package com.safety.service.service.impl;

import com.safety.common.exception.BusinessException;
import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.dto.HazardDTO;
import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardActionMapper;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.support.HazardCreateTransactionRunner;
import com.safety.service.service.support.HazardRequestIdLookup;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.redisson.api.RLock;
import org.redisson.api.RedissonClient;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * 验证 HazardServiceImpl 创建链路：
 * 1. 使用 Redisson Watchdog 2 参 tryLock（不传入固定 leaseTime）；
 * 2. 分布式锁严格包裹整个独立事务代理（先加锁 → 事务提交 → 刷缓存 → 解锁）。
 */
@ExtendWith(MockitoExtension.class)
class HazardServiceLockBoundaryTest {

    @Mock
    private HazardMapper hazardMapper;
    @Mock
    private HazardActionMapper hazardActionMapper;
    @Mock
    private StringRedisTemplate redisTemplate;
    @Mock
    private RedissonClient redissonClient;
    @Mock
    private HazardRequestIdLookup requestIdLookup;
    @Mock
    private HazardCreateTransactionRunner createTxRunner;
    @Mock
    private RLock lock;

    private HazardServiceImpl service;

    @BeforeEach
    void setUp() {
        service = new HazardServiceImpl(
                hazardMapper,
                hazardActionMapper,
                null,
                redisTemplate,
                redissonClient,
                null,
                requestIdLookup,
                createTxRunner);
        service.init();
    }

    private void stubLockAcquisition() throws Exception {
        when(redissonClient.getLock(anyString())).thenReturn(lock);
        when(lock.tryLock(3, TimeUnit.SECONDS)).thenReturn(true);
        when(lock.isHeldByCurrentThread()).thenReturn(true);
    }

    private void stubSuccessfulPersistence() throws Exception {
        stubLockAcquisition();
        doAnswer(invocation -> {
            Supplier<?> supplier = invocation.getArgument(0);
            return supplier.get();
        }).when(createTxRunner).runInTransaction(any());

        Hazard saved = new Hazard();
        saved.setId(101L);
        saved.setStatus(0);
        doAnswer(invocation -> {
            Hazard h = invocation.getArgument(0);
            h.setId(101L);
            return 1;
        }).when(hazardMapper).insert(any(Hazard.class));
        when(hazardMapper.selectById(101L)).thenReturn(saved);
    }

    @Test
    void createUsesWatchdogTryLockAndUnlocksAfterTransactionAndCacheInvalidation() throws Exception {
        stubSuccessfulPersistence();

        HazardDTO dto = new HazardDTO();
        dto.setCategoryList(List.of("fire/fire_lane_blocked"));
        service.create(11L, dto);

        verify(lock, never()).tryLock(3, 10, TimeUnit.SECONDS);

        InOrder order = inOrder(lock, createTxRunner, redisTemplate);
        order.verify(lock).tryLock(3, TimeUnit.SECONDS);
        order.verify(createTxRunner).runInTransaction(any());
        order.verify(redisTemplate).delete("safety:hazard:101");
        order.verify(lock).unlock();
    }

    @Test
    void createAiUsesWatchdogTryLockAndUnlocksAfterTransactionAndCacheInvalidation() throws Exception {
        stubSuccessfulPersistence();

        AiHazardDTO dto = new AiHazardDTO();
        dto.setUserId(12L);
        dto.setCategory("fire/fire_lane_blocked");
        service.createAi(dto);

        verify(lock, never()).tryLock(3, 10, TimeUnit.SECONDS);

        InOrder order = inOrder(lock, createTxRunner, redisTemplate);
        order.verify(lock).tryLock(3, TimeUnit.SECONDS);
        order.verify(createTxRunner).runInTransaction(any());
        order.verify(redisTemplate).delete("safety:hazard:101");
        order.verify(lock).unlock();
    }

    @Test
    void createReleasesLockAfterTransactionFailure() throws Exception {
        stubLockAcquisition();
        doThrow(new BusinessException(409, "image file already used"))
                .when(createTxRunner).runInTransaction(any());

        HazardDTO dto = new HazardDTO();
        dto.setCategoryList(List.of("fire/fire_lane_blocked"));
        BusinessException ex = assertThrows(BusinessException.class, () -> service.create(13L, dto));
        assertEquals(409, ex.getCode());

        InOrder order = inOrder(lock, createTxRunner);
        order.verify(lock).tryLock(3, TimeUnit.SECONDS);
        order.verify(createTxRunner).runInTransaction(any());
        order.verify(lock).unlock();
        verify(redisTemplate, never()).delete(anyString());
    }

    @Test
    void transactionRunnerRequiresNewIndependentTransactionAndRollbacksOnCheckedException() throws NoSuchMethodException {
        Method runMethod = HazardCreateTransactionRunner.class.getMethod("runInTransaction", Supplier.class);
        Transactional tx = runMethod.getAnnotation(Transactional.class);
        assertNotNull(tx, "HazardCreateTransactionRunner.runInTransaction must declare @Transactional");
        assertEquals(Propagation.REQUIRES_NEW, tx.propagation(),
                "must use REQUIRES_NEW so caller outer transaction cannot defer commit past lock unlock");
        assertTrue(Arrays.asList(tx.rollbackFor()).contains(Exception.class),
                "must preserve rollbackFor = Exception.class");
    }
}
