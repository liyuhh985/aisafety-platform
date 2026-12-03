package com.safety.service.service.support;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import java.util.function.Supplier;

/**
 * 在外层分布式锁内开启并提交严格独立业务事务的执行器。
 *
 * <p>通过独立 Spring Bean + {@link Propagation#REQUIRES_NEW} 确保即使外层调用方未来存在事务，
 * 本次建单事务也会独立提交，控制权返回给外层锁的 finally 块之前数据库写入已确定提交，
 * 避免“锁提前释放但事务尚未提交”的并发窗口。
 */
@Service
public class HazardCreateTransactionRunner {

    @Transactional(
            propagation = Propagation.REQUIRES_NEW,
            rollbackFor = Exception.class
    )
    public <T> T runInTransaction(Supplier<T> action) {
        return action.get();
    }
}
