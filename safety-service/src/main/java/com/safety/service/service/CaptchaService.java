package com.safety.service.service;

import cn.hutool.captcha.CaptchaUtil;
import cn.hutool.captcha.LineCaptcha;
import com.safety.common.constant.RedisConstant;
import com.safety.common.exception.BusinessException;
import com.safety.pojo.vo.CaptchaVO;
import lombok.RequiredArgsConstructor;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.regex.Pattern;

@Service
@RequiredArgsConstructor
public class CaptchaService {

    private static final Pattern UUID_PATTERN = Pattern.compile(
            "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$");

    private static final RedisScript<Long> VERIFY_SCRIPT = new DefaultRedisScript<>(
            """
            local saved = redis.call('GET', KEYS[1])
            if not saved then
                return 0
            end
            if saved == ARGV[1] then
                redis.call('DEL', KEYS[1])
                redis.call('DEL', KEYS[2])
                return 1
            end
            local attempts = redis.call('INCR', KEYS[2])
            redis.call('EXPIRE', KEYS[2], ARGV[2])
            if attempts >= tonumber(ARGV[3]) then
                redis.call('DEL', KEYS[1])
                redis.call('DEL', KEYS[2])
                return -1
            end
            return -2
            """,
            Long.class);

    private final StringRedisTemplate redisTemplate;

    public CaptchaVO createChallenge() {
        LineCaptcha captcha = CaptchaUtil.createLineCaptcha(140, 44, 4, 80);
        String challengeId = UUID.randomUUID().toString();
        String answer = normalizeAnswer(captcha.getCode());
        redisTemplate.opsForValue().set(
                RedisConstant.CAPTCHA_PREFIX + challengeId,
                answer,
                RedisConstant.CAPTCHA_TTL_SECONDS,
                TimeUnit.SECONDS);
        return new CaptchaVO(
                challengeId,
                captcha.getImageBase64Data(),
                RedisConstant.CAPTCHA_TTL_SECONDS);
    }

    public void verifyAndConsume(String challengeId, String inputCode) {
        if (challengeId == null || !UUID_PATTERN.matcher(challengeId).matches()) {
            throw new BusinessException(400, "安全验证标识不合法");
        }
        Long result = redisTemplate.execute(
                VERIFY_SCRIPT,
                List.of(
                        RedisConstant.CAPTCHA_PREFIX + challengeId,
                        RedisConstant.CAPTCHA_ATTEMPTS_PREFIX + challengeId),
                normalizeAnswer(inputCode),
                String.valueOf(RedisConstant.CAPTCHA_TTL_SECONDS),
                String.valueOf(RedisConstant.CAPTCHA_MAX_ATTEMPTS));
        if (result == null || result == 0L) {
            throw new BusinessException(400, "安全验证已过期，请刷新后重试");
        }
        if (result == -1L) {
            throw new BusinessException(400, "安全验证错误次数过多，请刷新后重试");
        }
        if (result != 1L) {
            throw new BusinessException(400, "安全验证码错误");
        }
    }

    private static String normalizeAnswer(String value) {
        return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
    }
}
