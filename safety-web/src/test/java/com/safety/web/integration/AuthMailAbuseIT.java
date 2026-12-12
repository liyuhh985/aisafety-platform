package com.safety.web.integration;

import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import com.safety.pojo.vo.CaptchaVO;
import com.safety.service.service.CaptchaService;
import com.safety.service.service.MailAbuseGuard;
import com.safety.web.SafetyApplication;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

/**
 * 注册发码挑战、预算和熔断脚本的真实 Redis 容器验证。
 */
@SpringBootTest(classes = SafetyApplication.class)
class AuthMailAbuseIT extends AbstractContainerSupport {

    @Autowired
    private CaptchaService captchaService;

    @Autowired
    private MailAbuseGuard mailAbuseGuard;

    @Autowired
    private StringRedisTemplate redisTemplate;

    @BeforeEach
    void clearAuthMailKeys() {
        Set<String> keys = redisTemplate.keys("safety:captcha*");
        if (keys != null && !keys.isEmpty()) {
            redisTemplate.delete(keys);
        }
        keys = redisTemplate.keys("safety:mail:*");
        if (keys != null && !keys.isEmpty()) {
            redisTemplate.delete(keys);
        }
    }

    @AfterEach
    void restoreGuardDefaults() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailHourlyLimit", 5L);
        ReflectionTestUtils.setField(mailAbuseGuard, "emailDailyLimit", 10L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipHourlyLimit", 10L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipDailyLimit", 30L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalMinuteLimit", 10L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalDailyLimit", 300L);
        ReflectionTestUtils.setField(mailAbuseGuard, "failureThreshold", 5L);
        ReflectionTestUtils.setField(mailAbuseGuard, "failureWindowSeconds", 600L);
        ReflectionTestUtils.setField(mailAbuseGuard, "openSeconds", 300L);
        clearAuthMailKeys();
    }

    @Test
    void captchaIsConsumedOnceAndAttemptsUseIndependentNamespace() {
        CaptchaVO challenge = captchaService.createChallenge();
        String answerKey = RedisConstant.CAPTCHA_PREFIX + challenge.getChallengeId();
        String answer = redisTemplate.opsForValue().get(answerKey);

        assertNotNull(answer);
        captchaService.verifyAndConsume(challenge.getChallengeId(), answer);

        assertNull(redisTemplate.opsForValue().get(answerKey));
        assertNull(redisTemplate.opsForValue().get(
                RedisConstant.CAPTCHA_ATTEMPTS_PREFIX + challenge.getChallengeId()));
        assertThrows(BusinessException.class,
                () -> captchaService.verifyAndConsume(challenge.getChallengeId(), answer));
    }

    @Test
    void captchaRejectsSuffixedKeyCollisionAndBlocksAfterRepeatedErrors() {
        CaptchaVO challenge = captchaService.createChallenge();

        BusinessException collision = assertThrows(BusinessException.class,
                () -> captchaService.verifyAndConsume(
                        challenge.getChallengeId() + ":attempts", "1"));
        assertEquals(400, collision.getCode());

        for (int attempt = 1; attempt <= 4; attempt++) {
            BusinessException wrong = assertThrows(BusinessException.class,
                    () -> captchaService.verifyAndConsume(challenge.getChallengeId(), "ZZZZ"));
            assertEquals(400, wrong.getCode());
        }
        BusinessException exhausted = assertThrows(BusinessException.class,
                () -> captchaService.verifyAndConsume(challenge.getChallengeId(), "ZZZZ"));
        assertEquals("安全验证错误次数过多，请刷新后重试", exhausted.getMessage());
    }

    @Test
    void mailBudgetCooldownAndCircuitUseRealRedisScripts() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "emailDailyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipDailyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalMinuteLimit", 1L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalDailyLimit", 100L);

        mailAbuseGuard.acquire("one@example.com", "203.0.113.1");
        BusinessException global = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("two@example.com", "203.0.113.2"));
        assertEquals(429, global.getCode());

        clearAuthMailKeys();
        BusinessException cooldown = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("same@example.com", "203.0.113.3"));
        assertEquals(429, cooldown.getCode());

        clearAuthMailKeys();
        ReflectionTestUtils.setField(mailAbuseGuard, "failureThreshold", 2L);
        ReflectionTestUtils.setField(mailAbuseGuard, "failureWindowSeconds", 600L);
        ReflectionTestUtils.setField(mailAbuseGuard, "openSeconds", 300L);
        mailAbuseGuard.recordFailure();
        mailAbuseGuard.recordFailure();

        BusinessException openCircuit = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("three@example.com", "203.0.113.4"));
        assertEquals(503, openCircuit.getCode());
    }
}
