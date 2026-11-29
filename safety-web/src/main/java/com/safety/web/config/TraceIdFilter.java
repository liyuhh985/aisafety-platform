package com.safety.web.config;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

/**
 * 入口全链路 TraceId 过滤器。
 *
 * <p>独立于 SecurityConfig 构造注入，确保不破坏既有 WebMvc 安全切片测试；
 * 请求进入时将合法化的 traceId 写入 MDC 与响应头，请求离开时务必在 finally 中清理防复用串台。
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class TraceIdFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {
        String traceId = TraceContext.resolveOrGenerate(request.getHeader(TraceContext.TRACE_ID_HEADER));
        String previous = MDC.get(TraceContext.TRACE_ID_MDC_KEY);
        try {
            MDC.put(TraceContext.TRACE_ID_MDC_KEY, traceId);
            response.setHeader(TraceContext.TRACE_ID_HEADER, traceId);
            filterChain.doFilter(request, response);
        } finally {
            if (previous != null) {
                MDC.put(TraceContext.TRACE_ID_MDC_KEY, previous);
            } else {
                MDC.remove(TraceContext.TRACE_ID_MDC_KEY);
            }
        }
    }
}
