package com.safety.web.integration;

import com.safety.pojo.entity.VectorSyncOutbox;
import com.safety.service.mapper.VectorSyncOutboxMapper;
import com.safety.service.service.VectorSyncOutboxService;
import com.safety.web.SafetyApplication;
import com.safety.web.service.VectorDeleteOutboxWorker;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 向量删除 Outbox 租约与 Fencing Token（claim_version）真 MySQL 容器验证（F4）。
 */
@SpringBootTest(classes = SafetyApplication.class)
class OutboxFencingIT extends AbstractContainerSupport {

    @Autowired
    private VectorSyncOutboxService outboxService;

    @Autowired
    private VectorSyncOutboxMapper outboxMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @MockBean
    private VectorDeleteOutboxWorker vectorDeleteOutboxWorker;

    @Test
    void f4StaleWorkerCannotOverwriteTaskAfterLeaseReclaim() throws InterruptedException {
        long docId = 900101L;
        outboxService.enqueueDelete("tb_hazard_case", docId);

        // MySQL DATETIME 无毫秒精度，JVM 传入 >= 500ms 时会被四舍五入进位到下一整秒，短轮询越过该 1 秒边界
        Optional<VectorSyncOutbox> found = Optional.empty();
        for (int i = 0; i < 15 && found.isEmpty(); i++) {
            found = outboxService.findClaimable(20).stream()
                    .filter(t -> Long.valueOf(docId).equals(t.getDocId()))
                    .findFirst();
            if (found.isEmpty()) {
                Thread.sleep(200);
            }
        }
        VectorSyncOutbox task = found.orElseThrow();
        Long taskId = task.getId();
        assertEquals(0, task.getClaimVersion());

        // Worker A 抢占成功 -> claim_version 变为 1
        Integer workerAVersion = outboxService.claim(task);
        assertEquals(1, workerAVersion);

        // Worker B 持旧 claim_version=0 且未超时时无法重复领取
        assertNull(outboxService.claim(task));

        // 模拟 Worker A 假死超过 5 分钟租约窗口
        jdbcTemplate.update(
                "UPDATE tb_vector_sync_outbox SET locked_at = DATE_SUB(NOW(), INTERVAL 10 MINUTE) WHERE id = ?",
                taskId);

        VectorSyncOutbox reclaimed = outboxMapper.selectById(taskId);
        assertNotNull(reclaimed);
        Integer workerBVersion = outboxService.claim(reclaimed);
        assertEquals(2, workerBVersion);

        // Worker A 苏醒后持旧 version=1 执行任何终态或重试更新都必须影响 0 行
        assertFalse(outboxService.markSucceeded(taskId, workerAVersion));
        assertFalse(outboxService.markRetry(taskId, workerAVersion, 0, "stale retry"));
        assertFalse(outboxService.markFailed(taskId, workerAVersion, "stale fail"));

        VectorSyncOutbox stillOwnedByB = outboxMapper.selectById(taskId);
        assertEquals("PROCESSING", stillOwnedByB.getStatus());
        assertEquals(2, stillOwnedByB.getClaimVersion());

        // 新持有人 Worker B 用 version=2 提交成功
        assertTrue(outboxService.markSucceeded(taskId, workerBVersion));
        VectorSyncOutbox finished = outboxMapper.selectById(taskId);
        assertEquals("SUCCEEDED", finished.getStatus());
        assertEquals(2, finished.getClaimVersion());
    }
}
