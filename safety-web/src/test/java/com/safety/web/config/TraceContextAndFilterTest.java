package com.safety.web.config;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TraceContextAndFilterTest {

    @AfterEach
    void tearDown() {
        MDC.clear();
    }

    @Test
    void resolveOrGenerateSanitizesInjectionAndPreservesValidId() {
        assertEquals("trace_abc-123", TraceContext.resolveOrGenerate("trace_abc-123"));

        String sanitizedFromCrlf = TraceContext.resolveOrGenerate("abc\r\nFAKE_LOG");
        assertNotEquals("abc\r\nFAKE_LOG", sanitizedFromCrlf);
        assertEquals(16, sanitizedFromCrlf.length());

        String generatedFromNull = TraceContext.resolveOrGenerate(null);
        assertEquals(16, generatedFromNull.length());
    }

    @Test
    void filterSetsResponseHeaderAndClearsMdcEvenWhenDownstreamThrows() throws Exception {
        TraceIdFilter filter = new TraceIdFilter();
        MockHttpServletRequest req = new MockHttpServletRequest("GET", "/api/hazard/stats");
        req.addHeader(TraceContext.TRACE_ID_HEADER, "req-trace-999");
        MockHttpServletResponse resp = new MockHttpServletResponse();

        AtomicReference<String> observedInsideChain = new AtomicReference<>();
        MockFilterChain chain = new MockFilterChain() {
            @Override
            public void doFilter(jakarta.servlet.ServletRequest request, jakarta.servlet.ServletResponse response) {
                observedInsideChain.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
                throw new RuntimeException("boom");
            }
        };

        assertThrows(RuntimeException.class, () -> filter.doFilter(req, resp, chain));
        assertEquals("req-trace-999", observedInsideChain.get());
        assertEquals("req-trace-999", resp.getHeader(TraceContext.TRACE_ID_HEADER));
        assertNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
    }

    @Test
    void wrapWithMdcTransfersContextAcrossPooledThreadAndRestoresPreviousState() throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        try {
            // 先让复用工作线程残留一个旧 MDC 值，验证结束后能正确恢复而不被污染或漏清
            CountDownLatch prep = new CountDownLatch(1);
            pool.submit(() -> {
                MDC.put(TraceContext.TRACE_ID_MDC_KEY, "worker-old-trace");
                prep.countDown();
            });
            assertTrue(prep.await(2, TimeUnit.SECONDS));

            MDC.put(TraceContext.TRACE_ID_MDC_KEY, "parent-trace-777");
            AtomicReference<String> childObserved = new AtomicReference<>();
            Runnable wrapped = TraceContext.wrapWithMdc(() -> childObserved.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY)));

            CountDownLatch done = new CountDownLatch(1);
            AtomicReference<String> workerAfterRun = new AtomicReference<>();
            pool.submit(() -> {
                wrapped.run();
                workerAfterRun.set(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
                MDC.clear();
                done.countDown();
            });

            assertTrue(done.await(2, TimeUnit.SECONDS));
            assertEquals("parent-trace-777", childObserved.get());
            assertEquals("worker-old-trace", workerAfterRun.get());
            assertNotNull(MDC.get(TraceContext.TRACE_ID_MDC_KEY));
        } finally {
            pool.shutdownNow();
        }
    }
}
