package com.safety.web.config;

import com.safety.common.exception.BusinessException;
import com.safety.common.result.R;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GlobalExceptionHandlerStatusTest {

    @Test
    void businessRateLimitUsesHttp429() {
        GlobalExceptionHandler handler = new GlobalExceptionHandler();

        ResponseEntity<R<Void>> response = handler.handleBusiness(
                new BusinessException(429, "请求过于频繁"));

        assertEquals(HttpStatus.TOO_MANY_REQUESTS, response.getStatusCode());
        assertEquals(429, response.getBody().getCode());
    }
}
