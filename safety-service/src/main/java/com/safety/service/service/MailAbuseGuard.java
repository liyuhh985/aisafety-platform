package com.safety.service.service;

import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;

@Slf4j
@Service
@RequiredArgsConstructor
public class MailAbuseGuard {

    private static final RedisScript<Long> ACQUIRE_SCRIPT = new DefaultRedisScript<>(
            """
            if redis.call('EXISTS', KEYS[1]) == 1 then
                return -1
            end
            if redis.call('EXISTS', KEYS[2]) == 1 then
                return -2
            end
            for i = 3, 9 do
                local current = tonumber(redis.call('GET', KEYS[i]) or '0')
                if current >= tonumber(ARGV[i - 2]) then
                    return i - 1
                end
            end
            redis.call('SET', KEYS[2], '1', 'EX', ARGV[8])
            for i = 3, 9 do
                local nextValue = redis.call('INCR', KEYS[i])
                if nextValue == 1 then
                    redis.call('EXPIRE', KEYS[i], ARGV[i + 6])
                end
            end
            return 0
            """,
            Long.class);

    private static final RedisScript<Long> FAILURE_SCRIPT = new DefaultRedisScript<>(
            """
            local failures = redis.call('INCR', KEYS[2])
            if failures == 1 then
                redis.call('EXPIRE', KEYS[2], ARGV[2])
            end
            if failures >= tonumber(ARGV[1]) then
                redis.call('SET', KEYS[1], '1', 'EX', ARGV[3])
                redis.call('DEL', KEYS[2])
                return 1
            end
            return 0
            """,
            Long.class);

    private final StringRedisTemplate redisTemplate;

    @Value("${mail-abuse.email-cooldown-seconds:60}")
    private long emailCooldownSeconds = 60;
    @Value("${mail-abuse.email-hourly-limit:5}")
    private long emailHourlyLimit = 5;
    @Value("${mail-abuse.email-daily-limit:10}")
    private long emailDailyLimit = 10;
    @Value("${mail-abuse.ip-hourly-limit:10}")
    private long ipHourlyLimit = 10;
    @Value("${mail-abuse.ip-daily-limit:30}")
    private long ipDailyLimit = 30;
    @Value("${mail-abuse.global-minute-limit:10}")
    private long globalMinuteLimit = 10;
    @Value("${mail-abuse.global-hourly-limit:100}")
    private long globalHourlyLimit = 100;
    @Value("${mail-abuse.global-daily-limit:300}")
    private long globalDailyLimit = 300;
    @Value("${mail-abuse.failure-threshold:5}")
    private long failureThreshold = 5;
    @Value("${mail-abuse.failure-window-seconds:600}")
    private long failureWindowSeconds = 600;
    @Value("${mail-abuse.open-seconds:300}")
    private long openSeconds = 300;

    public void acquire(String email, String clientIp) {
        String identity = digest(email == null ? "" : email.trim().toLowerCase(Locale.ROOT));
        String network = digest(clientIp == null ? "" : clientIp.trim());
        String prefix = RedisConstant.MAIL_ABUSE_PREFIX;
        List<String> keys = List.of(
                prefix + "circuit:open",
                prefix + "cooldown:email:" + identity,
                prefix + "budget:email:hour:" + identity,
                prefix + "budget:email:day:" + identity,
                prefix + "budget:ip:hour:" + network,
                prefix + "budget:ip:day:" + network,
                prefix + "budget:global:minute",
                prefix + "budget:global:hour",
                prefix + "budget:global:day");
        Long result;
        try {
            result = redisTemplate.execute(
                    ACQUIRE_SCRIPT,
                    keys,
                    String.valueOf(emailHourlyLimit),
                    String.valueOf(emailDailyLimit),
                    String.valueOf(ipHourlyLimit),
                    String.valueOf(ipDailyLimit),
                    String.valueOf(globalMinuteLimit),
                    String.valueOf(globalHourlyLimit),
                    String.valueOf(globalDailyLimit),
                    String.valueOf(emailCooldownSeconds),
                    "3600", "86400", "3600", "86400", "60", "3600", "86400");
        } catch (RuntimeException e) {
            log.error("邮件滥用防护检查失败，按熔断处理", e);
            throw new BusinessException(503, "邮件服务繁忙，请稍后再试");
        }
        long code = result == null ? -1L : result;
        if (code == 0L) {
            return;
        }
        if (code == -1L) {
            throw new BusinessException(503, "邮件服务繁忙，请稍后再试");
        }
        if (code == -2L) {
            throw new BusinessException(429, "验证码发送过于频繁，请稍后再试");
        }
        if (code == 2L) {
            throw new BusinessException(429, "该邮箱验证码发送次数已达上限");
        }
        if (code == 3L) {
            throw new BusinessException(429, "该邮箱今日验证码发送次数已达上限");
        }
        if (code == 4L) {
            throw new BusinessException(429, "请求过于频繁，请稍后再试");
        }
        if (code == 5L) {
            throw new BusinessException(429, "该网络今日验证码请求已达上限");
        }
        throw new BusinessException(429, "邮件发送量已达安全上限，请稍后再试");
    }

    public void recordFailure() {
        try {
            Long opened = redisTemplate.execute(
                    FAILURE_SCRIPT,
                    List.of(
                            RedisConstant.MAIL_ABUSE_PREFIX + "circuit:open",
                            RedisConstant.MAIL_ABUSE_PREFIX + "circuit:failures"),
                    String.valueOf(failureThreshold),
                    String.valueOf(failureWindowSeconds),
                    String.valueOf(openSeconds));
            if (opened != null && opened == 1L) {
                log.warn("邮件发送连续失败达到阈值，熔断已开启 {} 秒", openSeconds);
            }
        } catch (RuntimeException e) {
            log.error("记录邮件发送失败次数时发生异常", e);
        }
    }

    public void recordSuccess() {
        try {
            redisTemplate.delete(RedisConstant.MAIL_ABUSE_PREFIX + "circuit:failures");
        } catch (RuntimeException e) {
            log.warn("清理邮件发送失败计数时发生异常", e);
        }
    }

    private static String digest(String value) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
