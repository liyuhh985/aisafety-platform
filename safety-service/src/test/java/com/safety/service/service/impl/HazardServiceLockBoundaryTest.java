package com.safety.service.service.impl;

import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.dto.HazardDTO;
import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardActionMapper;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.support.HazardRequestIdLookup;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.redisson.api.RLock;
import org.redisson.api.RedissonClient;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.util.List;
import java.util.concurrent.TimeUnit;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

/**
 * 验证 HazardServiceImpl 创建链路使用 Redisson Watchdog 续期（不传固定 leaseTime）。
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
                requestIdLookup);
        service.init();

        when(redissonClient.getLock(anyString())).thenReturn(lock);
        when(lock.isHeldByCurrentThread()).thenReturn(true);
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
    void createUsesWatchdogTryLockWithoutFixedLeaseTime() throws Exception {
        when(lock.tryLock(3, TimeUnit.SECONDS)).thenReturn(true);

        HazardDTO dto = new HazardDTO();
        dto.setCategoryList(List.of("fire/fire_lane_blocked"));
        service.create(11L, dto);

        verify(lock).tryLock(3, TimeUnit.SECONDS);
        verify(lock, never()).tryLock(3, 10, TimeUnit.SECONDS);
        verify(lock).unlock();
    }

    @Test
    void createAiUsesWatchdogTryLockWithoutFixedLeaseTime() throws Exception {
        when(lock.tryLock(3, TimeUnit.SECONDS)).thenReturn(true);

        AiHazardDTO dto = new AiHazardDTO();
        dto.setUserId(12L);
        dto.setCategory("fire/fire_lane_blocked");
        service.createAi(dto);

        verify(lock).tryLock(3, TimeUnit.SECONDS);
        verify(lock, never()).tryLock(3, 10, TimeUnit.SECONDS);
        verify(lock).unlock();
    }
}
