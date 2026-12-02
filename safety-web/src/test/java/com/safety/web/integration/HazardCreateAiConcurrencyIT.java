package com.safety.web.integration;

import com.safety.pojo.dto.AiHazardDTO;
import com.safety.pojo.vo.HazardVO;
import com.safety.service.mapper.HazardMapper;
import com.safety.service.service.HazardService;
import com.safety.web.SafetyApplication;
import org.junit.jupiter.api.RepeatedTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.jdbc.core.JdbcTemplate;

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
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;

@SpringBootTest(classes = SafetyApplication.class)
class HazardCreateAiConcurrencyIT extends AbstractContainerSupport {

    @Autowired
    private HazardService hazardService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @SpyBean
    private HazardMapper hazardMapper;

    @RepeatedTest(5)
    void concurrentCreateAiReturnsWinnerAfterBothInitialReadsMiss() throws Exception {
        String requestId = "req-it-ai-concurrent-" + UUID.randomUUID().toString().substring(0, 8);
        CyclicBarrier bothInitialReadsCompleted = new CyclicBarrier(2);
        AtomicInteger matchingReads = new AtomicInteger();

        doAnswer(invocation -> {
            Object result = invocation.callRealMethod();
            if (requestId.equals(invocation.getArgument(0))
                    && matchingReads.incrementAndGet() <= 2) {
                bothInitialReadsCompleted.await(10, TimeUnit.SECONDS);
            }
            return result;
        }).when(hazardMapper).selectByRequestId(anyString());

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
}