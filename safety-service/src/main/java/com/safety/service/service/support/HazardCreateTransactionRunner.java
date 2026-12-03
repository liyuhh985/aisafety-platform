package com.safety.service.service.support;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.function.Supplier;

/**
 * 在外层分布式锁内开启并提交独立业务事务的执行器。
 *
 * <p>通过独立 Spring Bean 触发 AOP 事务代理，确保数据库事务提交完成后
 * 控制权才返回给外层锁的 finally 块释放分布式锁，避免“锁提前释放但事务尚未提交”的并发窗口。
 */
@Service
public class HazardCreateTransactionRunner {

    @Transactional(rollbackFor = Exception.class)
    public <T> T runInTransaction(Supplier<T> action) {
        return action.get();
    }
}
