package com.safety.web.config;

import org.slf4j.MDC;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;

import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;

/**
 * 全链路 TraceId 上下文工具。
 *
 * <p>负责三件事：
 * 1. 生成与清洗合法的 traceId（防换行/控制字符日志伪造注入）；
 * 2. 提供线程池任务的 MDC 快照装饰器（解决 ThreadLocal 不跨池化线程传递问题）；
 * 3. 为出站 HTTP 请求注入 X-Trace-Id Header。
 */
public final class TraceContext {

    public static final String TRACE_ID_MDC_KEY = "traceId";
    public static final String TRACE_ID_HEADER = "X-Trace-Id";
    private static final Pattern SAFE_TRACE_PATTERN = Pattern.compile("^[A-Za-z0-9_-]{1,64}$");

    private TraceContext() {
    }

    /** 读取上游传入 traceId 并校验格式，不合法或为空时生成新的 16 位短 UUID。 */
    public static String resolveOrGenerate(String rawTraceId) {
        if (rawTraceId != null) {
            String trimmed = rawTraceId.trim();
            if (SAFE_TRACE_PATTERN.matcher(trimmed).matches()) {
                return trimmed;
            }
        }
        return UUID.randomUUID().toString().replace("-", "").substring(0, 16);
    }

    public static String currentTraceId() {
        return MDC.get(TRACE_ID_MDC_KEY);
    }

    /** 将当前线程 MDC 上下文快照透传到异步线程池任务中，并在执行完毕后恢复原上下文。 */
    public static Runnable wrapWithMdc(Runnable task) {
        if (task == null) {
            return () -> {
            };
        }
        Map<String, String> parentContext = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (parentContext != null) {
                    MDC.setContextMap(parentContext);
                } else {
                    MDC.clear();
                }
                task.run();
            } finally {
                if (previous != null) {
                    MDC.setContextMap(previous);
                } else {
                    MDC.clear();
                }
            }
        };
    }

    /** 在指定 TraceId 上下文中同步执行任务，并在结束后恢复外层 MDC。 */
    public static void runWithTrace(String rawTraceId, Runnable task) {
        String traceId = resolveOrGenerate(rawTraceId);
        String previous = MDC.get(TRACE_ID_MDC_KEY);
        try {
            MDC.put(TRACE_ID_MDC_KEY, traceId);
            task.run();
        } finally {
            if (previous != null) {
                MDC.put(TRACE_ID_MDC_KEY, previous);
            } else {
                MDC.remove(TRACE_ID_MDC_KEY);
            }
        }
    }

    /** 为出站 HTTP 请求头注入当前线程的 X-Trace-Id（若不存在则跳过）。 */
    public static void applyTraceHeader(HttpHeaders headers) {
        if (headers == null || headers.containsKey(TRACE_ID_HEADER)) {
            return;
        }
        String traceId = currentTraceId();
        if (traceId != null && !traceId.isBlank()) {
            headers.set(TRACE_ID_HEADER, traceId);
        }
    }

    /** RestTemplate 出站拦截器，自动携带当前线程的 X-Trace-Id。 */
    public static ClientHttpRequestInterceptor restTemplateInterceptor() {
        return (request, body, execution) -> {
            applyTraceHeader(request.getHeaders());
            return execution.execute(request, body);
        };
    }
}
