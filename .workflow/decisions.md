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

## 2026-12-04 - BM25 采用独立提交移植而非整分支合并

- 决定：以 `codex/hazard-lock-transaction-boundary @ 2f9bfb4` 为集成基线，只 cherry-pick BM25 来源提交 `d81c9ad`，不整分支 merge `codex/bm25-retrieval`。
- 原因：来源分支包含地址确认等无关提交；BM25 提交本身只涉及 13 个文件，且 `hybrid_search.py` 与集成基线一致。
- 决定：`config.py`、`server.py`、`.env.example` 采用双方增量合并，Provider Resilience、TraceId 和 BM25 配置/预热必须同时保留。
- 决定：`jieba`/`rank-bm25` 缺失时不得阻断服务导入；实际 BM25 调用抛出 `BM25Unavailable`，混合检索降级为向量结果，启动预热失败仅告警。
- 放弃的选项：整分支 merge、依赖缺失时直接服务启动失败、运行时回退旧 SQL LIKE 关键词检索。
- 影响范围：`ai-module` BM25 关键词分支、启动预热、依赖和环境示例。
- 合并结果：PR #14 于 2026-12-04 合入 `main`，merge commit `5e056a59200205b2fd670b473944aee665e50bcf`；合并后 CI Run `47281382181` 双绿。
- 后续复核条件：真实 MySQL 可用时重跑 66 条检索评估；若多实例或数据量达到十万级，再迁移独立搜索服务。
## 2026-12-12 - 注册发码采用一次性图形挑战和多维 Redis 预算

- 决定：发码前必须通过自托管图形验证码；挑战 120 秒过期、一次性消费，错误次数使用独立命名空间。
- 决定：邮箱、IP、全局分别设置冷却/分钟/小时/日预算，统一由 Redis Lua 原子检查并递增；邮箱和 IP 在 Key 中仅保存 SHA-256 摘要。
- 决定：SMTP 熔断只统计连接、认证、DNS、Socket、SMTP 4xx 和发件命令等基础设施故障；明确无效收件人错误不触发全局熔断。
- 原因：仅靠单 IP 分钟限流仍允许分布式来源发信，且个人 SMTP 账号会收到大量退信。
- 放弃的选项：立即接入第三方 CAPTCHA/SaaS、只用 Nginx 封 IP、将所有 MailException 统一计入熔断。
- 影响范围：`AuthController`、`CaptchaService`、`MailService`、`MailAbuseGuard`、注册页、邮件防护配置和安全文档。
- 后续复核条件：CI `mvn verify` 容器测试全绿；部署后观察发码量、429/503、SMTP 失败和退信趋势。
