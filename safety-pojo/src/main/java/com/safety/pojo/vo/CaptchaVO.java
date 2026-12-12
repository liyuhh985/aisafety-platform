package com.safety.pojo.vo;

import lombok.AllArgsConstructor;
import lombok.Data;

@Data
@AllArgsConstructor
public class CaptchaVO {
    private String challengeId;
    private String image;
    private long expiresInSeconds;
}
