# 文档入口

> 状态：current
> 最后核对：2026-11-29
> 最高规则：当前代码 > `docs/current` > `docs/evidence` > `docs/archive`。

## 当前真相层

- [current/README.md](./current/README.md) — 现行文档索引
- [current/project-overview.md](./current/project-overview.md) — 项目定位、技术栈、运行时架构、边界
- [current/agent-orchestration.md](./current/agent-orchestration.md) — LangGraph、状态、Skill、证据校验
- [current/reliability-and-consistency.md](./current/reliability-and-consistency.md) — 三类 Outbox、MQ、幂等、对账
- [current/api-streaming-and-frontend.md](./current/api-streaming-and-frontend.md) — API、SSE、interrupt、轮询
- [current/security-files-lifecycle.md](./current/security-files-lifecycle.md) — 认证、权限、状态机、文件、缓存
- [current/evaluation-observability-testing.md](./current/evaluation-observability-testing.md) — 评估、指标、测试、容量
- [current/interview-fact-card.md](./current/interview-fact-card.md) — 面试事实卡与禁止表述
- [current/repository-operations.md](./current/repository-operations.md) — 仓库分支、PR、清理与发布规范
- [current/feature-history.md](./current/feature-history.md) — PR #14 功能分离后的合并历史

## 前端补丁

- [current/patches/](./current/patches/) — 工单多类别、助手大类锁定、建单轮询补丁

## 面试记录

- [interview/interview-progress.md](./interview/interview-progress.md) — 面试训练进度与历次模拟记录
- [interview/2026-11-29-tech-stack-advancement-plan.md](./interview/2026-11-29-tech-stack-advancement-plan.md) — 技术栈进阶与每日面试计划

## 部署与运维

- [deployment/safety-platform-deployment.md](./deployment/safety-platform-deployment.md)
- [deployment/AI_DEPLOYMENT_INDEX.md](./deployment/AI_DEPLOYMENT_INDEX.md)
- [milvus-remote-runbook.md](./milvus-remote-runbook.md)
- [deployment/yydp-deployment.md](./deployment/yydp-deployment.md)

## 证据与历史

- [evidence/](./evidence/) — 实验、压测和复盘证据
- [archive/current-2026-11-26/](./archive/current-2026-11-26/) — 2026-11-29 文档清理前快照
- [archive/](./archive/) — 历史设计、计划、任务和旧规范
- [superpowers/](./superpowers/) — 实施计划与设计过程

## 约定

- `current`：可照着实现的现行事实。
- `evidence`：只证明实验结果或压测结果，不自动变成生产结论。
- `archive`：追溯历史和设计过程，不作为当前实现依据。
- 归档文档如与代码冲突，以代码为准。
