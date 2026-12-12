package com.safety.service.service;

import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import com.safety.pojo.vo.CaptchaVO;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.data.redis.core.script.RedisScript;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.matches;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CaptchaServiceTest {

    @Mock
    private StringRedisTemplate redisTemplate;
    @Mock
    private ValueOperations<String, String> valueOperations;

    @Test
    void createsShortLivedImageChallengeStoredInRedis() {
        when(redisTemplate.opsForValue()).thenReturn(valueOperations);
        CaptchaService service = new CaptchaService(redisTemplate);

        CaptchaVO challenge = service.createChallenge();

        assertNotNull(challenge.getChallengeId());
        assertTrue(challenge.getImage().startsWith("data:image/png;base64,"));
        assertEquals(120, challenge.getExpiresInSeconds());
        verify(valueOperations).set(
                matches(java.util.regex.Pattern.quote(RedisConstant.CAPTCHA_PREFIX)
                        + "[0-9a-f-]{36}"),
                matches("[A-Za-z0-9]{4}"),
                eq(RedisConstant.CAPTCHA_TTL_SECONDS),
                eq(TimeUnit.SECONDS));
    }

    @Test
    void successfulVerificationConsumesChallenge() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(1L);
        CaptchaService service = new CaptchaService(redisTemplate);

        service.verifyAndConsume("challenge-id", "Ab12");

        verify(redisTemplate).execute(
                any(RedisScript.class),
                anyList(),
                eq("AB12"),
                eq("120"),
                eq("5"));
    }

    @Test
    void expiredWrongAndExhaustedChallengesAreRejected() {
        when(redisTemplate.execute(any(RedisScript.class), anyList(), any(Object[].class)))
                .thenReturn(0L, -2L, -1L);
        CaptchaService service = new CaptchaService(redisTemplate);

        assertEquals("安全验证已过期，请刷新后重试",
                assertThrows(BusinessException.class,
                        () -> service.verifyAndConsume("expired", "1234")).getMessage());
        assertEquals("安全验证码错误",
                assertThrows(BusinessException.class,
                        () -> service.verifyAndConsume("wrong", "1234")).getMessage());
        assertEquals("安全验证错误次数过多，请刷新后重试",
                assertThrows(BusinessException.class,
                        () -> service.verifyAndConsume("exhausted", "1234")).getMessage());
    }
}



