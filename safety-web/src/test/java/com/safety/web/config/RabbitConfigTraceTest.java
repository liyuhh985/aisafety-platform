package com.safety.web.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.safety.web.service.HazardCreateResultPublisher;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.retry.MessageRecoverer;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class RabbitConfigTraceTest {

    @AfterEach
    void tearDown() {
        MDC.clear();
    }

    @Test
    void recovererKeepsMdcDuringFailedResultPublishAndRestoresItAfterward() {
        HazardCreateResultPublisher publisher = mock(HazardCreateResultPublisher.class);
        AtomicReference<String> observedTrace = new AtomicReference<>();
        doAnswer(inv -> {
            observedTrace.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            return null;
        }).when(publisher).failed(anyString(), anyString());

        MessageRecoverer recoverer = new RabbitConfig().hazardCreateMessageRecoverer(
                publisher, new ObjectMapper());
        MessageProperties props = new MessageProperties();
        props.setHeader(TraceContext.TRACE_ID_HEADER, "mq-failed-777");
        Message message = new Message(
                "{\"requestId\":\"req-failed\"}".getBytes(StandardCharsets.UTF_8), props);

        MDC.put(TraceContext.TRACE_ID_MDC_KEY, "outer-trace");
        try {
            assertThrows(AmqpRejectAndDontRequeueException.class,
                    () -> recoverer.recover(message, new RuntimeException("exhausted")));
            assertEquals("mq-failed-777", observedTrace.get());
            assertEquals("outer-trace", MDC.get(TraceContext.TRACE_ID_MDC_KEY));
        } finally {
            MDC.clear();
        }
    }

    @Test
    void recovererFallsBackToBodyTraceWhenHeaderMissing() {
        HazardCreateResultPublisher publisher = mock(HazardCreateResultPublisher.class);
        AtomicReference<String> observedTrace = new AtomicReference<>();
        doAnswer(inv -> {
            observedTrace.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            return null;
        }).when(publisher).failed(anyString(), anyString());

        MessageRecoverer recoverer = new RabbitConfig().hazardCreateMessageRecoverer(
                publisher, new ObjectMapper());
        Message message = new Message(
                "{\"requestId\":\"req-failed\",\"traceId\":\"body-failed-888\"}"
                        .getBytes(StandardCharsets.UTF_8),
                new MessageProperties());

        assertThrows(AmqpRejectAndDontRequeueException.class,
                () -> recoverer.recover(message, new RuntimeException("exhausted")));
        assertEquals("body-failed-888", observedTrace.get());
        assertNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
    }
}
