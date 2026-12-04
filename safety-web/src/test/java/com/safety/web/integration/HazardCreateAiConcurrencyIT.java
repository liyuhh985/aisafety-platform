package com.safety.web.integration;

import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.vo.HazardVO;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.HazardService;
import com.safety.web.SafetyApplication;
import org.junit.jupiter.api.RepeatedTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.config.BeanPostProcessor;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

@SpringBootTest(classes = SafetyApplication.class)
@Import(HazardCreateAiConcurrencyIT.MapperReadBarrierConfiguration.class)
class HazardCreateAiConcurrencyIT extends AbstractContainerSupport {

    @Autowired
    private HazardService hazardService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @RepeatedTest(5)
    void concurrentCreateAiReturnsWinnerAfterBothInitialReadsMiss() throws Exception {
        String requestId = "req-it-ai-concurrent-" + UUID.randomUUID().toString().substring(0, 8);
        Integer existingRows = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM tb_hazard WHERE request_id = ?",
                Integer.class,
                requestId);
        assertEquals(0, existingRows,
                "requestId must be unused before the concurrency test");
        MapperReadBarrier.configure(requestId);

        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Callable<HazardVO> concurrentCreate =
                    () -> hazardService.createAi(dto(requestId));
            Future<HazardVO> first = executor.submit(concurrentCreate);
            Future<HazardVO> second = executor.submit(concurrentCreate);

            HazardVO firstResult = first.get(15, TimeUnit.SECONDS);
            HazardVO secondResult = second.get(15, TimeUnit.SECONDS);

            assertNotNull(firstResult);
            assertNotNull(secondResult);
            assertEquals(firstResult.getId(), secondResult.getId(),
                    "duplicate requestId must resolve to the same hazard");
            Integer persistedRows = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM tb_hazard WHERE request_id = ?",
                    Integer.class,
                    requestId);
            assertEquals(1, persistedRows,
                    "unique requestId must produce exactly one hazard row");
        } finally {
            MapperReadBarrier.clear();
            executor.shutdownNow();
        }
    }

    private AiHazardDTO dto(String requestId) {
        AiHazardDTO dto = new AiHazardDTO();
        dto.setRequestId(requestId);
        dto.setUserId(1L);
        dto.setCategory("fire/fire_lane_blocked");
        dto.setCategoryList(java.util.List.of("fire/fire_lane_blocked"));
        dto.setDescription("并发唯一索引回查测试");
        dto.setAddress("测试地址");
        return dto;
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class MapperReadBarrierConfiguration {

        @Bean
        static BeanPostProcessor hazardMapperReadBarrierPostProcessor() {
            return new BeanPostProcessor() {
                @Override
                public Object postProcessAfterInitialization(Object bean, String beanName) {
                    if (!(bean instanceof HazardMapper mapper)) {
                        return bean;
                    }
                    return Proxy.newProxyInstance(
                            HazardMapper.class.getClassLoader(),
                            new Class<?>[]{HazardMapper.class},
                            new BarrierInvocationHandler(mapper));
                }
            };
        }
    }

    static final class MapperReadBarrier {

        private static volatile String requestId;
        private static volatile CyclicBarrier bothReadsCompleted;
        private static final AtomicInteger matchingReads = new AtomicInteger();

        private MapperReadBarrier() {
        }

        static void configure(String expectedRequestId) {
            requestId = expectedRequestId;
            bothReadsCompleted = new CyclicBarrier(2);
            matchingReads.set(0);
        }

        static void clear() {
            requestId = null;
            bothReadsCompleted = null;
            matchingReads.set(0);
        }

        static void awaitAfterMatchingRead(Method method, Object[] args, Object result)
                throws Exception {
            String expectedRequestId = requestId;
            CyclicBarrier barrier = bothReadsCompleted;
            if (expectedRequestId == null || barrier == null
                    || !"selectByRequestId".equals(method.getName())
                    || args == null || args.length != 1
                    || !expectedRequestId.equals(args[0])) {
                return;
            }
            if (matchingReads.incrementAndGet() <= 2) {
                assertNull(result,
                        "both initial requestId lookups must miss before any insert");
                barrier.await(10, TimeUnit.SECONDS);
            }
        }
    }

    private static final class BarrierInvocationHandler implements InvocationHandler {

        private final HazardMapper target;

        private BarrierInvocationHandler(HazardMapper target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
            if (method.getDeclaringClass() == Object.class) {
                return method.invoke(target, args);
            }
            Object result;
            try {
                result = method.invoke(target, args);
            } catch (InvocationTargetException e) {
                throw e.getCause();
            }
            MapperReadBarrier.awaitAfterMatchingRead(method, args, result);
            return result;
        }
    }
}