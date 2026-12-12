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
    void clearAndSetOpenLimits() {
        clearAuthMailKeys();
        setOpenLimits();
    }

    @AfterEach
    void restoreGuardDefaults() {
        resetGuardFields();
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
        String answer = redisTemplate.opsForValue().get(
                RedisConstant.CAPTCHA_PREFIX + challenge.getChallengeId());
        String wrong = "AAAA".equals(answer) ? "BBBB" : "AAAA";

        BusinessException collision = assertThrows(BusinessException.class,
                () -> captchaService.verifyAndConsume(
                        challenge.getChallengeId() + ":attempts", "1"));
        assertEquals("安全验证标识不合法", collision.getMessage());

        for (int attempt = 1; attempt <= 4; attempt++) {
            BusinessException rejected = assertThrows(BusinessException.class,
                    () -> captchaService.verifyAndConsume(challenge.getChallengeId(), wrong));
            assertEquals("安全验证码错误", rejected.getMessage());
        }
        BusinessException exhausted = assertThrows(BusinessException.class,
                () -> captchaService.verifyAndConsume(challenge.getChallengeId(), wrong));
        assertEquals("安全验证错误次数过多，请刷新后重试", exhausted.getMessage());
    }

    @Test
    void emailCooldownUsesRealRedis() {
        mailAbuseGuard.acquire("same@example.com", "203.0.113.10");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("same@example.com", "203.0.113.10"));

        assertEquals("验证码发送过于频繁，请稍后再试", rejected.getMessage());
    }

    @Test
    void emailHourlyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailHourlyLimit", 1L);
        mailAbuseGuard.acquire("hour@example.com", "203.0.113.11");
        clearCooldownKeys();

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("hour@example.com", "203.0.113.11"));

        assertEquals("该邮箱验证码发送次数已达上限", rejected.getMessage());
    }

    @Test
    void emailDailyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailDailyLimit", 1L);
        mailAbuseGuard.acquire("day@example.com", "203.0.113.12");
        clearCooldownKeys();

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("day@example.com", "203.0.113.12"));

        assertEquals("该邮箱今日验证码发送次数已达上限", rejected.getMessage());
    }

    @Test
    void ipHourlyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "ipHourlyLimit", 1L);
        mailAbuseGuard.acquire("ip-one@example.com", "203.0.113.13");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("ip-two@example.com", "203.0.113.13"));

        assertEquals("请求过于频繁，请稍后再试", rejected.getMessage());
    }

    @Test
    void ipDailyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "ipDailyLimit", 1L);
        mailAbuseGuard.acquire("ip-day-one@example.com", "203.0.113.14");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("ip-day-two@example.com", "203.0.113.14"));

        assertEquals("该网络今日验证码请求已达上限", rejected.getMessage());
    }

    @Test
    void globalMinuteLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "globalMinuteLimit", 1L);
        mailAbuseGuard.acquire("global-minute-one@example.com", "203.0.113.15");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("global-minute-two@example.com", "203.0.113.16"));

        assertEquals("邮件发送量已达安全上限，请稍后再试", rejected.getMessage());
    }

    @Test
    void globalHourlyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "globalHourlyLimit", 1L);
        mailAbuseGuard.acquire("global-hour-one@example.com", "203.0.113.17");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("global-hour-two@example.com", "203.0.113.18"));

        assertEquals("邮件发送量已达安全上限，请稍后再试", rejected.getMessage());
    }

    @Test
    void globalDailyLimitUsesRealRedis() {
        ReflectionTestUtils.setField(mailAbuseGuard, "globalDailyLimit", 1L);
        mailAbuseGuard.acquire("global-day-one@example.com", "203.0.113.19");

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("global-day-two@example.com", "203.0.113.20"));

        assertEquals("邮件发送量已达安全上限，请稍后再试", rejected.getMessage());
    }

    @Test
    void circuitOpensAfterInfrastructureFailuresAndBlocksAcquire() {
        ReflectionTestUtils.setField(mailAbuseGuard, "failureThreshold", 2L);
        mailAbuseGuard.recordFailure();
        mailAbuseGuard.recordFailure();

        BusinessException rejected = assertThrows(BusinessException.class,
                () -> mailAbuseGuard.acquire("circuit@example.com", "203.0.113.21"));

        assertEquals(503, rejected.getCode());
        assertEquals("邮件服务繁忙，请稍后再试", rejected.getMessage());
    }

    private void clearAuthMailKeys() {
        deleteKeys("safety:captcha*");
        deleteKeys("safety:mail:*");
    }

    private void clearCooldownKeys() {
        deleteKeys("safety:mail:cooldown:*");
    }

    private void deleteKeys(String pattern) {
        Set<String> keys = redisTemplate.keys(pattern);
        if (keys != null && !keys.isEmpty()) {
            redisTemplate.delete(keys);
        }
    }

    private void setOpenLimits() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "emailDailyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "ipDailyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalMinuteLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalHourlyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "globalDailyLimit", 100L);
        ReflectionTestUtils.setField(mailAbuseGuard, "failureThreshold", 5L);
        ReflectionTestUtils.setField(mailAbuseGuard, "failureWindowSeconds", 600L);
        ReflectionTestUtils.setField(mailAbuseGuard, "openSeconds", 300L);
    }

    private void resetGuardFields() {
        ReflectionTestUtils.setField(mailAbuseGuard, "emailCooldownSeconds", 60L);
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
    }
}
