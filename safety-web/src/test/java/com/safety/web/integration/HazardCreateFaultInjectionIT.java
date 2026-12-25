package com.safety.web.integration;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.dto.HazardCreateMessage;
import com.safety.pojo.dto.HazardCreateResult;
import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.HazardService;
import com.safety.web.SafetyApplication;
import com.safety.web.config.TraceContext;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

/**
 * AI 异步建单链路真实容器故障注入测试（F1～F3）。
 *
 * <p>基于真实 MySQL 8、RabbitMQ 3.13 与 Redis 7 容器运行，验证：
 * 1. F1：MQ 重复消费幂等 + MySQL uk_tb_hazard_request_id 唯一索引约束真实生效；
 * 2. F2：消费异常重试 3 次耗尽后触发 MessageRecoverer，保留 X-Trace-Id 发送 FAILED 回执且原消息入 DLQ；
 * 3. F3：缺失 requestId 的毒丸消息直入 DLQ，不进入无效重试循环。
 */
@SpringBootTest(classes = SafetyApplication.class, properties = {
        "hazard.create.exchange=hazard.create.exchange.injection-it",
        "hazard.create.dlx=hazard.create.dlx.injection-it",
        "hazard.create.queue=hazard.create.request.q.injection-it",
        "hazard.create.routing-key=hazard.create.requested.injection-it",
        "hazard.create.dlq=hazard.create.dlq.injection-it",
        "hazard.create.result-queue=hazard.create.result.q.injection-it",
        "hazard.create.result-routing-key=hazard.create.result.injection-it"
})
class HazardCreateFaultInjectionIT extends AbstractContainerSupport {

    @Autowired
    private RabbitTemplate rabbitTemplate;

    @Autowired
    private RabbitAdmin rabbitAdmin;

    @Autowired
    private RabbitListenerEndpointRegistry listenerRegistry;

    @Autowired
    private HazardMapper hazardMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private ObjectMapper objectMapper;

    @SpyBean
    private HazardService hazardService;

    @Value("${hazard.create.exchange}")
    private String exchange;

    @Value("${hazard.create.queue}")
    private String queue;

    @Value("${hazard.create.routing-key}")
    private String routingKey;

    @Value("${hazard.create.dlq}")
    private String dlq;

    @Value("${hazard.create.result-queue}")
    private String resultQueue;

    @BeforeEach
    void purgeQueues() {
        awaitCreateConsumerReady();
        rabbitAdmin.purgeQueue(queue, false);
        rabbitAdmin.purgeQueue(dlq, false);
        rabbitAdmin.purgeQueue(resultQueue, false);
        warmUpCreateConsumer();
    }

    private void warmUpCreateConsumer() {
        reset(hazardService);
        String requestId = "req-it-warmup-" + UUID.randomUUID().toString().substring(0, 8);
        HazardCreateMessage payload = new HazardCreateMessage();
        payload.setRequestId(requestId);
        payload.setUserId(1L);
        payload.setCategory("fire/fire_lane_blocked");
        payload.setDescription("warm up hazard create consumer");

        try {
            sendWithTrace(objectMapper.writeValueAsBytes(payload), "trace-it-warmup");
            Message reply = receiveNonNull(resultQueue, 15_000L);
            HazardCreateResult result = objectMapper.readValue(reply.getBody(), HazardCreateResult.class);
            assertEquals("SUCCESS", result.getStatus());
            assertEquals(requestId, result.getRequestId());
            rabbitAdmin.purgeQueue(queue, false);
            rabbitAdmin.purgeQueue(dlq, false);
            rabbitAdmin.purgeQueue(resultQueue, false);
        } catch (Exception e) {
            throw new IllegalStateException("hazard create consumer warm-up failed", e);
        }
    }

    private void awaitCreateConsumerReady() {
        long deadline = System.currentTimeMillis() + 15_000L;
        RuntimeException lastFailure = null;
        while (System.currentTimeMillis() < deadline) {
            try {
                boolean listenersRunning = listenerRegistry.getListenerContainers().stream()
                        .allMatch(MessageListenerContainer::isRunning);
                int consumers = rabbitAdmin.getQueueInfo(queue).getConsumerCount();
                if (listenersRunning && consumers > 0) {
                    return;
                }
            } catch (RuntimeException e) {
                lastFailure = e;
            }
            try {
                Thread.sleep(100L);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("interrupted while waiting for hazard consumer", e);
            }
        }
        throw new IllegalStateException(
                "hazard create listener was not ready within 15000ms", lastFailure);
    }

    @Test
    void f1DuplicateMessagesAreIdempotentAndUniqueIndexRejectsDuplicateInsert() throws Exception {
        String requestId = "req-it-f1-" + UUID.randomUUID().toString().substring(0, 8);
        HazardCreateMessage payload = new HazardCreateMessage();
        payload.setRequestId(requestId);
        payload.setUserId(1L);
        payload.setCategory("fire/fire_lane_blocked");
        payload.setDescription("消防通道堆放杂物");
        payload.setAddress("某园区 1 号楼东侧");

        byte[] body = objectMapper.writeValueAsBytes(payload);
        sendWithTrace(body, "trace-f1-first");

        Message firstReply = receiveNonNull(resultQueue, 10_000L);
        HazardCreateResult firstResult = objectMapper.readValue(firstReply.getBody(), HazardCreateResult.class);
        assertEquals("SUCCESS", firstResult.getStatus());
        assertEquals(requestId, firstResult.getRequestId());
        assertNotNull(firstResult.getHazardId());
        assertEquals("trace-f1-first",
                firstReply.getMessageProperties().getHeaders().get(TraceContext.TRACE_ID_HEADER));

        // 发送同一 requestId 的重复 MQ 消息
        sendWithTrace(body, "trace-f1-dup");

        Message secondReply = receiveNonNull(resultQueue, 10_000L);
        HazardCreateResult secondResult = objectMapper.readValue(secondReply.getBody(), HazardCreateResult.class);
        assertEquals("SUCCESS", secondResult.getStatus());
        assertEquals(firstResult.getHazardId(), secondResult.getHazardId());
        assertEquals("trace-f1-dup",
                secondReply.getMessageProperties().getHeaders().get(TraceContext.TRACE_ID_HEADER));

        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM tb_hazard WHERE request_id = ?", Integer.class, requestId);
        assertEquals(1, count);

        // 直接绕过业务前置查询验证 MySQL 唯一索引 uk_tb_hazard_request_id 物理拦截
        Hazard duplicateRow = new Hazard();
        duplicateRow.setUserId(1L);
        duplicateRow.setHazardTypes("消防安全/占用消防通道");
        duplicateRow.setSeverity(1);
        duplicateRow.setStatus(0);
        duplicateRow.setRequestId(requestId);
        assertThrows(DuplicateKeyException.class, () -> hazardMapper.insert(duplicateRow));
    }

    @Test
    void f2RetriesExhaustedPublishesFailedWithTraceAndRoutesToDlq() throws Exception {
        String requestId = "req-it-f2-" + UUID.randomUUID().toString().substring(0, 8);
        String traceId = "trace-f2-dlq-001";

        doThrow(new RuntimeException("simulated mysql transient failure"))
                .when(hazardService)
                .createAi(argThat((AiHazardDTO dto) -> dto != null && requestId.equals(dto.getRequestId())));

        HazardCreateMessage payload = new HazardCreateMessage();
        payload.setRequestId(requestId);
        payload.setUserId(1L);
        payload.setCategory("fire/fire_lane_blocked");
        payload.setDescription("模拟重试耗尽进死信");

        sendWithTrace(objectMapper.writeValueAsBytes(payload), traceId);

        verify(hazardService, timeout(10_000).times(3))
                .createAi(argThat(dto -> dto != null && requestId.equals(dto.getRequestId())));

        Message failedReply = receiveNonNull(resultQueue, 10_000L);
        HazardCreateResult result = objectMapper.readValue(failedReply.getBody(), HazardCreateResult.class);
        assertEquals("FAILED", result.getStatus());
        assertEquals(requestId, result.getRequestId());
        assertEquals(traceId, failedReply.getMessageProperties().getHeaders().get(TraceContext.TRACE_ID_HEADER));

        Message deadLetter = receiveNonNull(dlq, 10_000L);
        HazardCreateMessage deadBody = objectMapper.readValue(deadLetter.getBody(), HazardCreateMessage.class);
        assertEquals(requestId, deadBody.getRequestId());
    }

    @Test
    void f3PoisonMessageMissingRequestIdRoutesDirectlyToDlq() throws Exception {
        long isolatedUserId = 88888L;
        String json = "{\"userId\":" + isolatedUserId + ",\"category\":\"fire/fire_lane_blocked\"}";
        sendWithTrace(json.getBytes(StandardCharsets.UTF_8), "trace-f3-poison");

        Message deadLetter = receiveNonNull(dlq, 10_000L);
        String body = new String(deadLetter.getBody(), StandardCharsets.UTF_8);
        assertEquals(true, body.contains("88888"));
        verify(hazardService, never()).createAi(
                argThat(dto -> dto != null && Long.valueOf(isolatedUserId).equals(dto.getUserId())));
    }

    private void sendWithTrace(byte[] body, String traceId) {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setHeader(TraceContext.TRACE_ID_HEADER, traceId);
        rabbitTemplate.send(exchange, routingKey, new Message(body, props));
    }

    private Message receiveNonNull(String queueName, long timeoutMs) {
        Message msg = rabbitTemplate.receive(queueName, timeoutMs);
        assertNotNull(msg, "Expected message in queue " + queueName + " within " + timeoutMs + "ms");
        return msg;
    }
}
