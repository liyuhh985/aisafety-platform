package com.safety.service.service;

import com.safety.common.exception.BusinessException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MailAbuseGuardTest {

    private static final String EMAIL = "person@example.com";
    private static final String IP = "203.0.113.8";

    @Mock
    private StringRedisTemplate redisTemplate;

    @Test
    void acquireUsesHashedIdentityAndSingleAtomicBudgetScript() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(0L);
        MailAbuseGuard guard = new MailAbuseGuard(redisTemplate);

        guard.acquire(EMAIL, IP);

        @SuppressWarnings("unchecked")
        ArgumentCaptor<List<String>> keys = ArgumentCaptor.forClass(List.class);
        verify(redisTemplate).execute(any(RedisScript.class), keys.capture(), any(Object[].class));
        assertFalse(String.join(",", keys.getValue()).contains(EMAIL));
        assertFalse(String.join(",", keys.getValue()).contains(IP));
    }

    @Test
    void openCircuitFailsClosed() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(-1L);
        MailAbuseGuard guard = new MailAbuseGuard(redisTemplate);

        BusinessException raised = assertThrows(BusinessException.class,
                () -> guard.acquire(EMAIL, IP));

        assertEquals(503, raised.getCode());
        assertEquals("邮件服务繁忙，请稍后再试", raised.getMessage());
    }

    @Test
    void emailCooldownAndBudgetAreReportedAsRateLimited() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(-2L, 2L, 3L);
        MailAbuseGuard guard = new MailAbuseGuard(redisTemplate);

        BusinessException cooldown = assertThrows(BusinessException.class,
                () -> guard.acquire(EMAIL, IP));
        BusinessException hourly = assertThrows(BusinessException.class,
                () -> guard.acquire(EMAIL, IP));
        BusinessException daily = assertThrows(BusinessException.class,
                () -> guard.acquire(EMAIL, IP));

        assertEquals(429, cooldown.getCode());
        assertEquals(429, hourly.getCode());
        assertEquals(429, daily.getCode());
        assertEquals("验证码发送过于频繁，请稍后再试", cooldown.getMessage());
        assertEquals("该邮箱验证码发送次数已达上限", hourly.getMessage());
        assertEquals("该邮箱今日验证码发送次数已达上限", daily.getMessage());
    }

    @Test
    void ipAndGlobalBudgetFailuresDoNotRevealEmailIdentity() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(4L, 5L, 6L, 7L, 8L);
        MailAbuseGuard guard = new MailAbuseGuard(redisTemplate);

        assertEquals("请求过于频繁，请稍后再试",
                assertThrows(BusinessException.class, () -> guard.acquire(EMAIL, IP)).getMessage());
        assertEquals("该网络今日验证码请求已达上限",
                assertThrows(BusinessException.class, () -> guard.acquire(EMAIL, IP)).getMessage());
        assertEquals("邮件发送量已达安全上限，请稍后再试",
                assertThrows(BusinessException.class, () -> guard.acquire(EMAIL, IP)).getMessage());
        assertEquals("邮件发送量已达安全上限，请稍后再试",
                assertThrows(BusinessException.class, () -> guard.acquire(EMAIL, IP)).getMessage());
        assertEquals("邮件发送量已达安全上限，请稍后再试",
                assertThrows(BusinessException.class, () -> guard.acquire(EMAIL, IP)).getMessage());
    }

    @Test
    void smtpFailureCountsAndSuccessResetsCircuit() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(1L);
        MailAbuseGuard guard = new MailAbuseGuard(redisTemplate);

        guard.recordFailure();
        guard.recordSuccess();

        verify(redisTemplate).execute(any(RedisScript.class), anyList(), any(Object[].class));
        verify(redisTemplate).delete("safety:mail:circuit:failures");
    }
}
