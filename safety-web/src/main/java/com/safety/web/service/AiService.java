package com.safety.web.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.safety.web.config.TraceContext;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RequestCallback;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.util.UriComponentsBuilder;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import jakarta.annotation.PreDestroy;
import java.io.IOException;
import java.net.URI;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import lombok.extern.slf4j.Slf4j;

/**
 * 调用 Python AI 模块的 HTTP 客户端。
 * Python 服务启动: cd ai-module && python server.py (端口 8000)
 */
@Slf4j
@Service
public class AiService {

    private static final String DEFAULT_AI_BASE = "http://127.0.0.1:8000/api/ai";
    private static final String INTERNAL_TOKEN_HEADER = "X-Internal-Token";
    private static final ObjectMapper JSON = new ObjectMapper();

    private final RestTemplate rest;
    @Value("${ai.base-url:" + DEFAULT_AI_BASE + "}")
    private String aiBase;
    @Value("${ai.internal-token:}")
    private String internalToken;
    private final ExecutorService streamExecutor;
    private final MeterRegistry meterRegistry;

    public AiService() {
        this(createRestTemplate(), DEFAULT_AI_BASE, "", createStreamExecutor(), new SimpleMeterRegistry());
    }

    @Autowired
    public AiService(
            @Value("${ai.base-url:" + DEFAULT_AI_BASE + "}") String aiBase,
            @Value("${ai.internal-token:}") String internalToken,
            MeterRegistry meterRegistry) {
        this(createRestTemplate(), aiBase, internalToken, createStreamExecutor(), meterRegistry);
    }

    AiService(RestTemplate rest, String aiBase, String internalToken) {
        this(rest, aiBase, internalToken, createStreamExecutor(), new SimpleMeterRegistry());
    }

    AiService(RestTemplate rest, String aiBase, String internalToken,
              ExecutorService streamExecutor) {
        this(rest, aiBase, internalToken, streamExecutor, new SimpleMeterRegistry());
    }

    AiService(RestTemplate rest, String aiBase, String internalToken,
              ExecutorService streamExecutor, MeterRegistry meterRegistry) {
        this.rest = rest;
        this.aiBase = aiBase;
        this.internalToken = internalToken;
        this.streamExecutor = streamExecutor;
        this.meterRegistry = meterRegistry != null ? meterRegistry : new SimpleMeterRegistry();
        registerExecutorGauges();
    }

    private void registerExecutorGauges() {
        if (streamExecutor instanceof ThreadPoolExecutor pool) {
            Gauge.builder("ai_stream_executor_active_threads", pool, ThreadPoolExecutor::getActiveCount)
                    .description("AI 流式线程池当前活跃线程数")
                    .register(meterRegistry);
            Gauge.builder("ai_stream_executor_queue_size", pool, p -> p.getQueue().size())
                    .description("AI 流式线程池当前阻塞队列长度")
                    .register(meterRegistry);
        }
    }

    private static ThreadPoolExecutor createStreamExecutor() {
        return new ThreadPoolExecutor(
                8,
                8,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy());
    }

    private Future<?> submitStreamTask(
            String endpoint, Runnable task, StreamObservation observation) {
        try {
            return streamExecutor.submit(TraceContext.wrapWithMdc(task));
        } catch (RejectedExecutionException e) {
            observation.finish("rejected");
            log.warn("stream executor saturated endpoint={}", endpoint);
            throw new AiStreamBusyException(e);
        }
    }

    private String requireInternalToken() {
        if (internalToken == null || internalToken.isBlank()) {
            throw new IllegalStateException("ai.internal-token is not configured");
        }
        return internalToken;
    }

    private HttpHeaders internalHeaders(MediaType contentType) {
        HttpHeaders headers = new HttpHeaders();
        if (contentType != null) {
            headers.setContentType(contentType);
        }
        headers.set(INTERNAL_TOKEN_HEADER, requireInternalToken());
        TraceContext.applyTraceHeader(headers);
        return headers;
    }

    private static RestTemplate createRestTemplate() {
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(10_000);
        factory.setReadTimeout(180_000);
        RestTemplate template = new RestTemplate(factory);
        template.getInterceptors().add(TraceContext.restTemplateInterceptor());
        return template;
    }

    @PreDestroy
    void shutdown() {
        streamExecutor.shutdown();
    }

    /**
     * 完整分析（非流式），返回 JSON。
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> analyze(MultipartFile file, String text, Long userId) throws IOException {
        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("text", text != null ? text : "请分析这张图片中的安全隐患，并生成报告");
        if (userId != null) {
            body.add("user_id", String.valueOf(userId));
        }
        if (file != null && !file.isEmpty()) {
            body.add("file", new ByteArrayResource(file.getBytes()) {
                @Override
                public String getFilename() { return file.getOriginalFilename(); }
            });
        }
        HttpHeaders headers = internalHeaders(MediaType.MULTIPART_FORM_DATA);
        HttpEntity<MultiValueMap<String, Object>> request = new HttpEntity<>(body, headers);

        ResponseEntity<Map> response = rest.postForEntity(
                aiBase + "/analyze", request, Map.class);
        return response.getBody();
    }

    /**
     * SSE 流式分析，返回 SseEmitter 供 Controller 直接推给前端。
     */
    public SseEmitter analyzeStream(MultipartFile file, String text, Long userId) throws IOException {
        SseEmitter emitter = new SseEmitter(300_000L);
        final String requestToken = requireInternalToken();

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("text", text != null ? text : "请分析这张图片中的安全隐患，并生成报告");
        if (userId != null) {
            body.add("user_id", String.valueOf(userId));
        }
        if (file != null && !file.isEmpty()) {
            body.add("file", new ByteArrayResource(file.getBytes()) {
                @Override
                public String getFilename() { return file.getOriginalFilename(); }
            });
        }

        final MultiValueMap<String, Object> finalBody = body;
        StreamObservation observation = new StreamObservation("analyze_stream");
        StreamCancellation cancellation = new StreamCancellation(observation);
        emitter.onCompletion(cancellation::cancel);
        emitter.onTimeout(cancellation::cancel);
        emitter.onError(error -> cancellation.cancel());

        Future<?> future = submitStreamTask("analyze_stream", () -> executeSseStream(
                "analyze_stream",
                "/analyze/stream",
                emitter,
                cancellation,
                observation,
                req -> {
                    req.getHeaders().setContentType(MediaType.MULTIPART_FORM_DATA);
                    req.getHeaders().set(INTERNAL_TOKEN_HEADER, requestToken);
                    TraceContext.applyTraceHeader(req.getHeaders());
                    new org.springframework.http.converter.FormHttpMessageConverter()
                            .write(finalBody, MediaType.MULTIPART_FORM_DATA, req);
                }), observation);
        cancellation.setFuture(future);

        return emitter;
    }

    private void executeSseStream(
            String endpoint,
            String path,
            SseEmitter emitter,
            StreamCancellation cancellation,
            StreamObservation observation,
            RequestCallback reqCallback) {
        String outcome = "error";
        try {
            rest.execute(
                    aiBase + path,
                    HttpMethod.POST,
                    reqCallback,
                    resp -> {
                        cancellation.setUpstreamCloser(resp::close);
                        try (var reader = new java.io.BufferedReader(
                                new java.io.InputStreamReader(resp.getBody()))) {
                            String line;
                            while ((line = reader.readLine()) != null) {
                                if (cancellation.isCancelled()) {
                                    return null;
                                }
                                if (line.startsWith("data: ")) {
                                    emitter.send(SseEmitter.event().data(line.substring(6)));
                                }
                            }
                        }
                        cancellation.clearUpstreamCloser();
                        if (!cancellation.isCancelled()) {
                            cancellation.finish();
                            emitter.complete();
                        }
                        return null;
                    }
            );
            outcome = cancellation.isCancelled() ? "cancelled" : "success";
        } catch (Exception e) {
            if (cancellation.isCancelled()) {
                outcome = "cancelled";
            } else {
                outcome = "error";
                log.warn("SSE stream failed endpoint={} error={}", endpoint, e.getMessage());
                cancellation.finish();
                try { emitter.completeWithError(e); } catch (Exception ignored) {}
            }
        } finally {
            observation.finish(outcome);
        }
    }

    /**
     * AI 助手 ReAct SSE 流式多轮问答（JSON body）。
     */
    public SseEmitter assistantStream(String message, String sessionId, Long userId) {
        return assistantStream(message, sessionId, userId, "", "");
    }

    /**
     * AI 助手 ReAct SSE 流式多轮问答（JSON body），带前端大类提示。
     */
    public SseEmitter assistantStream(String message, String sessionId, Long userId,
                                      String selectedMajorCode, String interruptReply) {
        SseEmitter emitter = new SseEmitter(300_000L);
        final String requestToken = requireInternalToken();

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("message", message == null ? "" : message);
        payload.put("session_id", sessionId == null ? "" : sessionId);
        payload.put("user_id", userId);
        payload.put("selected_major_code", selectedMajorCode == null ? "" : selectedMajorCode);
        payload.put("interrupt_reply", interruptReply == null ? "" : interruptReply);
        final String finalBody;
        try {
            finalBody = JSON.writeValueAsString(payload);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("failed to encode AI assistant request", e);
        }
        StreamObservation observation = new StreamObservation("assistant_stream");
        StreamCancellation cancellation = new StreamCancellation(observation);
        emitter.onCompletion(cancellation::cancel);
        emitter.onTimeout(cancellation::cancel);
        emitter.onError(error -> cancellation.cancel());

        Future<?> future = submitStreamTask("assistant_stream", () -> executeSseStream(
                "assistant_stream",
                "/assistant/stream",
                emitter,
                cancellation,
                observation,
                req -> {
                    req.getHeaders().setContentType(MediaType.APPLICATION_JSON);
                    req.getHeaders().set(INTERNAL_TOKEN_HEADER, requestToken);
                    TraceContext.applyTraceHeader(req.getHeaders());
                    req.getHeaders().setAccept(java.util.Collections.singletonList(MediaType.TEXT_EVENT_STREAM));

                    var bytes = finalBody.getBytes(java.nio.charset.StandardCharsets.UTF_8);
                    req.getBody().write(bytes);
                }), observation);
        cancellation.setFuture(future);

        return emitter;
    }
        /**
     * AI 助手 ReAct SSE 流式多轮问答（multipart，有图时用）。
     */
    public SseEmitter assistantStream(String message, String sessionId, Long userId, MultipartFile file) throws IOException {
        return assistantStream(message, sessionId, userId, "", file);
    }

    /**
     * AI 助手 ReAct SSE 流式多轮问答（multipart，有图时用），带前端大类提示。
     */
    public SseEmitter assistantStream(String message, String sessionId, Long userId,
                                      String selectedMajorCode, MultipartFile file) throws IOException {
        return assistantStream(message, sessionId, userId, selectedMajorCode, file, null, null);
    }

    public SseEmitter assistantStream(String message, String sessionId, Long userId,
                                      String selectedMajorCode, MultipartFile file,
                                      String imageUrl, Long imageFileId) throws IOException {
        if (file == null || file.isEmpty()) {
            return assistantStream(message, sessionId, userId, selectedMajorCode, "");
        }
        SseEmitter emitter = new SseEmitter(300_000L);
        final String requestToken = requireInternalToken();

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("message", message == null ? "" : message);
        body.add("session_id", sessionId == null ? "" : sessionId);
        body.add("user_id", userId);
        body.add("selected_major_code", selectedMajorCode == null ? "" : selectedMajorCode);
        if (imageUrl != null && !imageUrl.isBlank()) {
            body.add("image_url", imageUrl);
        }
        if (imageFileId != null) {
            body.add("image_file_id", imageFileId);
        }
        body.add("file", new ByteArrayResource(file.getBytes()) {
            @Override public String getFilename() { return file.getOriginalFilename(); }
        });

        final MultiValueMap<String, Object> finalBody = body;
        StreamObservation observation = new StreamObservation("assistant_stream_multipart");
        StreamCancellation cancellation = new StreamCancellation(observation);
        emitter.onCompletion(cancellation::cancel);
        emitter.onTimeout(cancellation::cancel);
        emitter.onError(error -> cancellation.cancel());

        Future<?> future = submitStreamTask("assistant_stream_multipart", () -> executeSseStream(
                "assistant_stream_multipart",
                "/assistant/stream",
                emitter,
                cancellation,
                observation,
                req -> {
                    req.getHeaders().setContentType(MediaType.MULTIPART_FORM_DATA);
                    req.getHeaders().set(INTERNAL_TOKEN_HEADER, requestToken);
                    TraceContext.applyTraceHeader(req.getHeaders());
                    new org.springframework.http.converter.FormHttpMessageConverter()
                            .write(finalBody, MediaType.MULTIPART_FORM_DATA, req);
                }), observation);
        cancellation.setFuture(future);

        return emitter;
    }

/** 代理 Python 的 AI 建单状态查询；404 返回 null。 */
    @SuppressWarnings("unchecked")
    public Map<String, Object> hazardCreateStatus(String requestId, Long userId) {
        try {
            URI url = UriComponentsBuilder
                    .fromHttpUrl(aiBase + "/hazard-create/requests/{requestId}")
                    .queryParam("user_id", userId)
                    .buildAndExpand(requestId)
                    .encode()
                    .toUri();
            HttpHeaders headers = internalHeaders(null);
            ResponseEntity<Map> response = rest.exchange(
                    url, HttpMethod.GET, new HttpEntity<Void>(null, headers), Map.class);
            return response.getBody();
        } catch (HttpClientErrorException.NotFound e) {
            return null;
        }
    }

/** 获取当前用户会话历史 */
    @SuppressWarnings("unchecked")
    public Map<String, Object> getHistory(String sessionId, Long userId) {
        URI url = UriComponentsBuilder
                .fromHttpUrl(aiBase + "/history")
                .queryParam("user_id", userId)
                .queryParam("session_id", sessionId)
                .build()
                .encode()
                .toUri();
        HttpHeaders headers = internalHeaders(null);
        ResponseEntity<Map> response = rest.exchange(
                url, HttpMethod.GET, new HttpEntity<Void>(null, headers), Map.class);
        return response.getBody();
    }

    /** 清除当前用户会话 */
    public void clearSession(String sessionId, Long userId) {
        URI url = UriComponentsBuilder
                .fromHttpUrl(aiBase + "/session")
                .queryParam("user_id", userId)
                .queryParam("session_id", sessionId)
                .build()
                .encode()
                .toUri();
        HttpHeaders headers = internalHeaders(null);
        rest.exchange(url, HttpMethod.DELETE,
                new HttpEntity<Void>(null, headers), Map.class);
    }

    private final class StreamObservation {
        private final String endpoint;
        private final Timer.Sample sample;
        private final AtomicBoolean finished = new AtomicBoolean();

        private StreamObservation(String endpoint) {
            this.endpoint = endpoint;
            this.sample = Timer.start(meterRegistry);
        }

        void finish(String outcome) {
            if (!finished.compareAndSet(false, true)) {
                return;
            }
            meterRegistry.counter("ai_stream_requests_total",
                    "endpoint", endpoint, "outcome", outcome).increment();
            sample.stop(Timer.builder("ai.stream.duration")
                    .tag("endpoint", endpoint)
                    .tag("outcome", outcome)
                    .register(meterRegistry));
        }
    }

    private static final class StreamCancellation {
        private final AtomicBoolean cancelled = new AtomicBoolean();
        private final AtomicBoolean finished = new AtomicBoolean();
        private final AtomicReference<Future<?>> future = new AtomicReference<>();
        private final AtomicReference<Runnable> upstreamCloser = new AtomicReference<>();
        private final StreamObservation observation;

        private StreamCancellation(StreamObservation observation) {
            this.observation = observation;
        }

        void cancel() {
            if (!cancelled.compareAndSet(false, true) || finished.get()) {
                return;
            }
            observation.finish("cancelled");
            Runnable closer = upstreamCloser.getAndSet(null);
            if (closer != null) {
                try {
                    closer.run();
                } catch (Exception ignored) {
                }
            }
            Future<?> task = future.get();
            if (task != null) {
                task.cancel(true);
            }
        }

        void setFuture(Future<?> task) {
            future.set(task);
            if (cancelled.get()) {
                task.cancel(true);
            }
        }

        void setUpstreamCloser(Runnable closer) {
            upstreamCloser.set(closer);
            if (cancelled.get()) {
                Runnable active = upstreamCloser.getAndSet(null);
                if (active != null) {
                    try {
                        active.run();
                    } catch (Exception ignored) {
                    }
                }
            }
        }

        void clearUpstreamCloser() {
            upstreamCloser.set(null);
        }

        boolean isCancelled() {
            return cancelled.get();
        }

        void finish() {
            finished.set(true);
            upstreamCloser.set(null);
        }
    }

    public void deleteVectors(String sourceTable, List<Long> ids) {
        HttpHeaders headers = internalHeaders(MediaType.APPLICATION_JSON);
        HttpEntity<Map<String, Object>> request = new HttpEntity<>(
                Map.of("table", sourceTable, "ids", ids), headers);
        try {
            rest.postForEntity(
                    aiBase + "/internal/vectors/delete", request, Map.class);
        } catch (HttpClientErrorException e) {
            int status = e.getStatusCode().value();
            // 请求本身没救的 4xx（表名非法 / 路径不存在 / 方法不对 / 参数错 / 冲突）→ 永久失败，重试无意义
            if (status == 400 || status == 404 || status == 405 || status == 409 || status == 422) {
                throw new VectorSyncPermanentException(
                        "Python AI rejected vector delete request: HTTP " + status);
            }
            // 401/403：内部 token 或权限问题 —— 运维修好配置后**同一个请求就能通**，所以必须可重试；
            // 同时打 ALERT 级别的日志（当前没有告警基础设施，先用 error 日志 + 重试到上限后转 FAILED 兜住）。
            if (status == 401 || status == 403) {
                log.error("[ALERT] vector delete unauthorized, HTTP {} — 需人工介入（内部 token/权限）；"
                        + "任务会按退避重试，达上限（10 次）后转为 FAILED", status);
            }
            // 429 限流 + 401/403 + 其他 4xx → 交回 worker 按可重试处理
            throw e;
        }
    }

    /** 健康检查 */
    public boolean isHealthy() {
        try {
            ResponseEntity<Map> resp = rest.getForEntity(aiBase + "/health", Map.class);
            return resp.getStatusCode().is2xxSuccessful();
        } catch (RestClientException e) {
            return false;
        }
    }
}
