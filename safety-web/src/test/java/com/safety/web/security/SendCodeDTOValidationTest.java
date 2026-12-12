package com.safety.web.security;

import com.safety.pojo.dto.SendCodeDTO;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

import java.util.Set;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SendCodeDTOValidationTest {

    private static ValidatorFactory validatorFactory;
    private static Validator validator;

    @BeforeAll
    static void createValidator() {
        validatorFactory = Validation.buildDefaultValidatorFactory();
        validator = validatorFactory.getValidator();
    }

    @AfterAll
    static void closeValidator() {
        validatorFactory.close();
    }

    @Test
    void acceptsUuidChallengeAndAlphanumericCode() {
        SendCodeDTO dto = validDto();

        assertTrue(validator.validate(dto).isEmpty());
    }

    @Test
    void rejectsSuffixedOrMalformedChallengeId() {
        SendCodeDTO dto = validDto();
        dto.setCaptchaId(UUID.randomUUID() + ":attempts");

        Set<ConstraintViolation<SendCodeDTO>> violations = validator.validate(dto);

        assertEquals(1, violations.size());
        assertEquals("安全验证标识不合法", violations.iterator().next().getMessage());
    }

    @Test
    void rejectsNonAlphanumericChallengeCode() {
        SendCodeDTO dto = validDto();
        dto.setCaptchaCode("<script>");

        Set<ConstraintViolation<SendCodeDTO>> violations = validator.validate(dto);

        assertEquals(1, violations.size());
        assertEquals("安全验证码不合法", violations.iterator().next().getMessage());
    }

    private static SendCodeDTO validDto() {
        SendCodeDTO dto = new SendCodeDTO();
        dto.setEmail("person@example.com");
        dto.setCaptchaId(UUID.randomUUID().toString());
        dto.setCaptchaCode("AB12");
        return dto;
    }
}
