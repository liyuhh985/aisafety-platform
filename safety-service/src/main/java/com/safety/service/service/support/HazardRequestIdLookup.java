package com.safety.service.service.support;

import com.safety.pojo.entity.Hazard;
import com.safety.service.mapper.HazardMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * 在唯一索引冲突后读取已提交的 requestId 记录。
 *
 * <p>必须通过 Spring 代理调用，使 REQUIRES_NEW 创建独立事务和独立 MyBatis SqlSession，
 * 绕过外层 RR 快照与原 Session 状态。禁止在同类中自调用本方法。
 */
@Service
@RequiredArgsConstructor
public class HazardRequestIdLookup {

    private final HazardMapper hazardMapper;

    @Transactional(propagation = Propagation.REQUIRES_NEW, readOnly = true)
    public Hazard findByRequestId(String requestId) {
        return hazardMapper.selectByRequestId(requestId);
    }
}