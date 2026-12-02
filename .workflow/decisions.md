# 项目决定

## 2026-11-30 - 使用个人工作流作为学习与开发的外层控制器

- 决定：学习、复习和面试练习通过 `E:\MyProjects\personal-workflow` 的状态、模式和证据协议管理；具体面试内容仍以本项目 `docs/interview/` 为唯一内容来源。
- 原因：聊天历史会丢失，且近期重复追问同一知识点；工作流可以读取台账、限制重复并要求掌握证据。
- 放弃的选项：继续只靠对话记忆推进；把全部面试内容复制进工作流状态文件。
- 影响范围：项目入口、学习计划、学习台账、面试资料索引和后续会话启动方式。
- 后续复核条件：至少完成一次 2026-12-01 的真实连续学习会话，并确认没有无理由重复。

## 2026-12-02 - 供应商韧性采用 Python 进程内许可制熔断

- 决定：在 `ai-module` 使用标准库实现按 `(base_url, model)` 隔离的端点熔断；每次调用持有 generation + ticket 许可，Agent 与 Vision 共用同一 Registry。
- 决定：401/402/403 立即打开当前端点并切备用；400/422/StreamCancelled 不计失败且不重试；首 Token 后绝不重放。
- 决定：Java 侧保持现有 `8+32` 线程池，不增加全局 `@CircuitBreaker`；SSE 与 LangGraph 图编排保持不变。
- 原因：在不引入重型依赖、不改变调用协议的前提下防止端点故障扩散，同时避免半开状态被旧调用污染。
- 放弃的选项：Java 全局熔断、Tenacity/Resilience4j Python 客户端、跨进程 Redis 熔断共享。
- 影响范围：`ai-module/core/provider_resilience.py`、Agent LLM 调用、VisionClient、配置与离线测试。
- 后续复核条件：推分支后双栈 CI 全绿；MIMO 额度恢复后完成一次真实主备 smoke；若多副本部署需要一致熔断，再单独立项跨进程方案。

## 2026-12-02 - 唯一冲突后的 requestId 回查使用新事务

- 决定：`createAi` 捕获 `DuplicateKeyException` 后，通过独立 `HazardRequestIdLookup` Bean 的 `REQUIRES_NEW` 事务读取已提交记录。
- 原因：原 RR 事务的 consistent read 可能继续返回首次快照中的 `null`；原 MyBatis Session 也不能提供跨事务可见性。
- 放弃的选项：全局切换 READ_COMMITTED、同事务 `FOR UPDATE`、依赖 MQ 重试兜底。
- 影响范围：仅 AI 建单冲突回查路径；外层 RR、MQ 协议和唯一索引保持不变。
- 后续复核条件：真实并发 `*IT`、全量单测和全部容器 IT 全绿；GitHub Actions Run `46908098110` 与收尾文档 Runs `46909364577` / `46910444858` 均已满足。