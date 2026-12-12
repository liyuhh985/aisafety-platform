package com.safety.service.service;

import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import jakarta.mail.SendFailedException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.mail.MailAuthenticationException;
import org.springframework.mail.MailSendException;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.matches;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class MailServiceErrorCodeTest {

    private static final String EMAIL = "e2e.codex@test.invalid";
    private static final String CLIENT_IP = "203.0.113.8";

    @Mock
    private JavaMailSender mailSender;
    @Mock
    private StringRedisTemplate redisTemplate;
    @Mock
    private ValueOperations<String, String> valueOperations;
    @Mock
    private MailAbuseGuard abuseGuard;

    @Test
    void expiredCodeIsBadRequest() {
        MailService service = serviceWithConsumeResult(0L);

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.verifyCode(EMAIL, "123456"));

        assertEquals(400, raised.getCode());
        assertEquals("验证码已过期，请重新获取", raised.getMessage());
    }

    @Test
    void wrongCodeIsBadRequest() {
        MailService service = serviceWithConsumeResult(-2L);

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.verifyCode(EMAIL, "000000"));

        assertEquals(400, raised.getCode());
        assertEquals("验证码错误", raised.getMessage());
    }

    @Test
    void tooManyWrongAttemptsConsumesCode() {
        MailService service = serviceWithConsumeResult(-1L);

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.verifyCode(EMAIL, "000000"));

        assertEquals(400, raised.getCode());
        assertEquals("验证码错误次数过多，请重新获取", raised.getMessage());
    }

    @Test
    void matchingCodeIsConsumed() {
        MailService service = serviceWithConsumeResult(1L);

        assertDoesNotThrow(() -> service.verifyCode(EMAIL, "123456"));

        verify(redisTemplate).execute(
                any(RedisScript.class),
                anyList(),
                eq("123456"),
                eq(String.valueOf(RedisConstant.EMAIL_CODE_TTL * 60)),
                eq("5"));
    }

    @Test
    void sendCodeAcquiresBudgetAndUsesSixDigitsAndMockedMailOnly() {
        when(redisTemplate.opsForValue()).thenReturn(valueOperations);
        MailService service = new MailService(mailSender, redisTemplate, abuseGuard);
        ReflectionTestUtils.setField(service, "from", "no-reply@test.invalid");

        service.sendCode(EMAIL, CLIENT_IP);

        verify(abuseGuard).acquire(EMAIL, CLIENT_IP);
        verify(valueOperations).set(
                eq(RedisConstant.EMAIL_CODE_PREFIX + EMAIL),
                matches("\\d{6}"),
                eq(RedisConstant.EMAIL_CODE_TTL),
                eq(TimeUnit.MINUTES));
        verify(mailSender).send(any(SimpleMailMessage.class));
        verify(abuseGuard).recordSuccess();
    }

    @Test
    void deniedBudgetDoesNotCreateCodeOrSendMail() {
        MailService service = new MailService(mailSender, redisTemplate, abuseGuard);
        doThrow(new BusinessException(429, "请求过于频繁"))
                .when(abuseGuard).acquire(EMAIL, CLIENT_IP);

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.sendCode(EMAIL, CLIENT_IP));

        assertEquals(429, raised.getCode());
        verify(redisTemplate, never()).opsForValue();
        verify(mailSender, never()).send(any(SimpleMailMessage.class));
    }

    @Test
    void smtpInfrastructureFailureRemovesCodeAndRecordsCircuitFailure() {
        when(redisTemplate.opsForValue()).thenReturn(valueOperations);
        doThrow(new MailAuthenticationException("smtp auth failed"))
                .when(mailSender).send(any(SimpleMailMessage.class));
        MailService service = new MailService(mailSender, redisTemplate, abuseGuard);
        ReflectionTestUtils.setField(service, "from", "no-reply@test.invalid");

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.sendCode(EMAIL, CLIENT_IP));

        assertEquals(503, raised.getCode());
        assertEquals("邮件服务暂时不可用，请稍后再试", raised.getMessage());
        verify(redisTemplate).delete(RedisConstant.EMAIL_CODE_PREFIX + EMAIL);
        verify(abuseGuard).recordFailure();
        verify(abuseGuard, never()).recordSuccess();
    }

    @Test
    void recipientRejectionDoesNotTripGlobalCircuit() {
        when(redisTemplate.opsForValue()).thenReturn(valueOperations);
        doThrow(new MailSendException("recipient rejected",
                new SendFailedException("invalid recipient")))
                .when(mailSender).send(any(SimpleMailMessage.class));
        MailService service = new MailService(mailSender, redisTemplate, abuseGuard);
        ReflectionTestUtils.setField(service, "from", "no-reply@test.invalid");

        BusinessException raised = assertThrows(BusinessException.class,
                () -> service.sendCode(EMAIL, CLIENT_IP));

        assertEquals(400, raised.getCode());
        assertEquals("邮箱验证码发送失败，请检查邮箱地址后重试", raised.getMessage());
        verify(redisTemplate).delete(RedisConstant.EMAIL_CODE_PREFIX + EMAIL);
        verify(abuseGuard, never()).recordFailure();
    }

    private MailService serviceWithConsumeResult(Long result) {
        when(redisTemplate.execute(
                any(RedisScript.class),
                anyList(),
                any(Object[].class))).thenReturn(result);
        return new MailService(mailSender, redisTemplate, abuseGuard);
    }
}
