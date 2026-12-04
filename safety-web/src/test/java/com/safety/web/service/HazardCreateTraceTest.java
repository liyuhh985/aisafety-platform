package com.safety.web.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.vo.HazardVO;
import com.safety.service.service.HazardService;
import com.safety.web.config.TraceContext;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessagePostProcessor;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.test.util.ReflectionTestUtils;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class HazardCreateTraceTest {

    @AfterEach
    void tearDown() {
        MDC.clear();
    }

    @Test
    void consumerReadsTraceHeaderAndClearsMdcAfterSuccessOrFailure() {
        HazardService service = mock(HazardService.class);
        HazardCreateResultPublisher publisher = mock(HazardCreateResultPublisher.class);
        AtomicReference<String> seenInService = new AtomicReference<>();

        when(service.createAi(any(AiHazardDTO.class))).thenAnswer(inv -> {
            seenInService.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            return HazardVO.builder().id(99L).build();
        });

        HazardCreateConsumer consumer = new HazardCreateConsumer(
                service, publisher, new ObjectMapper(), new SimpleMeterRegistry());
        String body = "{\"requestId\":\"req-123\",\"userId\":1,\"category\":\"fire/fire_lane_blocked\"}";

        MessageProperties props = new MessageProperties();
        props.setHeader(TraceContext.TRACE_ID_HEADER, "mq-trace-abc");
        consumer.onMessage(new Message(body.getBytes(StandardCharsets.UTF_8), props));
        assertEquals("mq-trace-abc", seenInService.get());
        assertNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));

        // 消费异常触发重试时也必须清理 MDC 防止污染下一次消费，且缺失 header 时回落至 requestId
        when(service.createAi(any(AiHazardDTO.class))).thenAnswer(inv -> {
            seenInService.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            throw new RuntimeException("db error");
        });
        assertThrows(RuntimeException.class,
                () -> consumer.onMessage(new Message(body.getBytes(StandardCharsets.UTF_8), new MessageProperties())));
        assertEquals("req-123", seenInService.get());
        assertNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
    }

    @Test
    void consumerFallsBackToBodyTraceWhenHeaderMissing() {
        HazardService service = mock(HazardService.class);
        HazardCreateResultPublisher publisher = mock(HazardCreateResultPublisher.class);
        AtomicReference<String> seenInService = new AtomicReference<>();
        when(service.createAi(any(AiHazardDTO.class))).thenAnswer(inv -> {
            seenInService.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            return HazardVO.builder().id(100L).build();
        });

        HazardCreateConsumer consumer = new HazardCreateConsumer(
                service, publisher, new ObjectMapper(), new SimpleMeterRegistry());
        String body = "{\"requestId\":\"req-body-trace\",\"userId\":1,"
                + "\"category\":\"fire/fire_lane_blocked\",\"traceId\":\"body-trace-777\"}";

        consumer.onMessage(new Message(body.getBytes(StandardCharsets.UTF_8), new MessageProperties()));

        assertEquals("body-trace-777", seenInService.get());
        assertNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
    }

    @Test
    void consumerHeaderWinsOverBodyTraceAndRequestId() {
        HazardService service = mock(HazardService.class);
        HazardCreateResultPublisher publisher = mock(HazardCreateResultPublisher.class);
        AtomicReference<String> seenInService = new AtomicReference<>();
        when(service.createAi(any(AiHazardDTO.class))).thenAnswer(inv -> {
            seenInService.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
            return HazardVO.builder().id(101L).build();
        });

        HazardCreateConsumer consumer = new HazardCreateConsumer(
                service, publisher, new ObjectMapper(), new SimpleMeterRegistry());
        String body = "{\"requestId\":\"req-precedence\",\"userId\":1,"
                + "\"category\":\"fire/fire_lane_blocked\",\"traceId\":\"body-trace\"}";
        MessageProperties props = new MessageProperties();
        props.setHeader(TraceContext.TRACE_ID_HEADER, "header-trace");

        consumer.onMessage(new Message(body.getBytes(StandardCharsets.UTF_8), props));

        assertEquals("header-trace", seenInService.get());
    }

    @Test
    void publisherAttachesTraceHeaderFromMdc() {
        RabbitTemplate rabbitTemplate = mock(RabbitTemplate.class);
        HazardCreateResultPublisher publisher = new HazardCreateResultPublisher(
                rabbitTemplate, new SimpleMeterRegistry());
        ReflectionTestUtils.setField(publisher, "exchange", "ex");
        ReflectionTestUtils.setField(publisher, "routingKey", "rk");

        AtomicReference<Message> processed = new AtomicReference<>();
        doAnswer(inv -> {
            MessagePostProcessor mpp = inv.getArgument(3);
            processed.set(mpp.postProcessMessage(new Message(new byte[0], new MessageProperties())));
            return null;
        }).when(rabbitTemplate).convertAndSend(eq("ex"), eq("rk"), any(Object.class), any(MessagePostProcessor.class));

        MDC.put(TraceContext.TRACE_ID_MDC_KEY, "pub-trace-555");
        publisher.succeeded("req-1", 10L);

        assertEquals("pub-trace-555",
                processed.get().getMessageProperties().getHeaders().get(TraceContext.TRACE_ID_HEADER));
    }
}
