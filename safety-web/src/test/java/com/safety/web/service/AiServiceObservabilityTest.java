package com.safety.web.service;

import com.safety.web.config.TraceContext;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class AiServiceObservabilityTest {

    @AfterEach
    void tearDown() {
        MDC.clear();
    }

    @Test
    void registersThreadPoolGaugesAndRecordsRejectedStreamCounter() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        AiService realPoolService = new AiService("http://python-ai:8000/api/ai", "token", registry);
        try {
            assertNotNull(registry.find("ai_stream_executor_active_threads").gauge());
            assertNotNull(registry.find("ai_stream_executor_queue_size").gauge());
        } finally {
            realPoolService.shutdown();
        }

        ExecutorService fullExecutor = mock(ExecutorService.class);
        doThrow(new RejectedExecutionException()).when(fullExecutor).submit(any(Runnable.class));
        AiService busyService = new AiService(
                new RestTemplate(), "http://python-ai:8000/api/ai", "token", fullExecutor, registry);

        assertThrows(AiStreamBusyException.class, () -> busyService.assistantStream("你好", "s-1", 1L));
        double rejected = registry.counter(
                "ai_stream_requests_total", "endpoint", "assistant_stream", "outcome", "rejected").count();
        assertEquals(1.0, rejected);
    }

    @Test
    void propagatesTraceHeaderAcrossAsyncStreamAndRecordsTimerAndSuccessCounter() throws Exception {
        RestTemplate rest = new RestTemplate();
        MockRestServiceServer server = MockRestServiceServer.bindTo(rest).build();
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ExecutorService singleThread = Executors.newSingleThreadExecutor();
        try {
            AiService service = new AiService(
                    rest, "http://python-ai:8000/api/ai", "shared-token", singleThread, registry);

            MDC.put(TraceContext.TRACE_ID_MDC_KEY, "trace-sse-2026");
            server.expect(requestTo("http://python-ai:8000/api/ai/assistant/stream"))
                    .andExpect(method(HttpMethod.POST))
                    .andExpect(header(TraceContext.TRACE_ID_HEADER, "trace-sse-2026"))
                    .andRespond(withSuccess("data: {\"type\":\"done\",\"content\":\"\"}\n\n", MediaType.TEXT_EVENT_STREAM));

            SseEmitter emitter = service.assistantStream("测试", "s-2", 9L);
            assertNotNull(emitter);

            singleThread.shutdown();
            singleThread.awaitTermination(3, TimeUnit.SECONDS);
            server.verify();

            double successCount = registry.counter(
                    "ai_stream_requests_total", "endpoint", "assistant_stream", "outcome", "success").count();
            assertEquals(1.0, successCount);
            assertEquals(1L, registry.timer(
                    "ai.stream.duration", "endpoint", "assistant_stream", "outcome", "success").count());
        } finally {
            singleThread.shutdownNow();
        }
    }

    @Test
    void streamTimerIncludesExecutorQueueTime() throws Exception {
        RestTemplate rest = new RestTemplate();
        MockRestServiceServer server = MockRestServiceServer.bindTo(rest).build();
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        ExecutorService queuedExecutor = mock(ExecutorService.class);
        Future<?> future = mock(Future.class);
        AtomicReference<Runnable> submitted = new AtomicReference<>();
        doAnswer(inv -> {
            submitted.set(inv.getArgument(0));
            return future;
        }).when(queuedExecutor).submit(any(Runnable.class));
        when(future.cancel(true)).thenReturn(true);

        try {
            AiService service = new AiService(
                    rest, "http://python-ai:8000/api/ai", "shared-token", queuedExecutor, registry);
            server.expect(requestTo("http://python-ai:8000/api/ai/assistant/stream"))
                    .andExpect(method(HttpMethod.POST))
                    .andRespond(withSuccess("data: {\"type\":\"done\",\"content\":\"\"}\n\n",
                            MediaType.TEXT_EVENT_STREAM));

            service.assistantStream("排队计时", "s-queue", 12L);
            Thread.sleep(120);
            submitted.get().run();
            server.verify();

            double elapsedMs = registry.timer(
                    "ai.stream.duration", "endpoint", "assistant_stream", "outcome", "success")
                    .totalTime(TimeUnit.MILLISECONDS);
            org.junit.jupiter.api.Assertions.assertTrue(elapsedMs >= 100.0,
                    "timer must include queue time, actual=" + elapsedMs);
        } finally {
            registry.close();
        }
    }

    @Test
    void forwardsTraceHeaderOnSynchronousInternalCalls() {
        RestTemplate rest = new RestTemplate();
        MockRestServiceServer server = MockRestServiceServer.bindTo(rest).build();
        AiService service = new AiService(rest, "http://python-ai:8000/api/ai", "shared-token");

        MDC.put(TraceContext.TRACE_ID_MDC_KEY, "trace-sync-001");
        server.expect(requestTo("http://python-ai:8000/api/ai/history?user_id=7&session_id=s-1"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(TraceContext.TRACE_ID_HEADER, "trace-sync-001"))
                .andRespond(withSuccess("{\"messages\":[]}", MediaType.APPLICATION_JSON));

        service.getHistory("s-1", 7L);
        server.verify();
    }
}
