# 当前项目文档索引

> 状态：current
> 最后核对：2026-11-29
> 最高规则：当前代码 > `docs/current` > `docs/evidence` > `docs/archive`。

## 现行文档

| 文档 | 内容 |
|---|---|
| [project-overview.md](./project-overview.md) | 项目定位、技术栈、运行时架构、核心闭环、能力边界、代码目录 |
| [agent-orchestration.md](./agent-orchestration.md) | LangGraph 节点、状态通道、分类与槽位、证据校验、Skill、检索重试、interrupt |
| [reliability-and-consistency.md](./reliability-and-consistency.md) | 三类 Outbox、RabbitMQ、幂等、claim fencing、对账、重试和容量边界 |
| [api-streaming-and-frontend.md](./api-streaming-and-frontend.md) | Java/Python/SSE 接口、事件契约、取消、轮询、前端状态 |
| [security-files-lifecycle.md](./security-files-lifecycle.md) | JWT、会话撤销、角色与对象级鉴权、工单状态机、文件生命周期、限流、缓存 |
| [evaluation-observability-testing.md](./evaluation-observability-testing.md) | 视觉与语义评估、指标边界、日志/指标/告警、测试与压测、工程缺口 |
| [interview-fact-card.md](./interview-fact-card.md) | 面试用项目事实卡：数字、边界、常见追问短答 |
| [repository-operations.md](./repository-operations.md) | 分支、PR、检查、合并后清理、归档和发布规范 |
| [feature-history.md](./feature-history.md) | PR #14 功能分离后的 merge 历史与原始提交映射 |

## 前端补丁

| 文档 | 内容 |
|---|---|
| [patches/hazard-multi-category-frontend-patch.md](./patches/hazard-multi-category-frontend-patch.md) | 工单多类别展示、一级大类筛选、地图底图降级 |
| [patches/ai-multi-hazard-frontend-patch.md](./patches/ai-multi-hazard-frontend-patch.md) | 助手多隐患会话、大类多选与锁定 |
| [patches/ai-hazard-create-mq-frontend-patch.md](./patches/ai-hazard-create-mq-frontend-patch.md) | `task_accepted`、requestId 状态轮询 |

## 独立区域

- 面试进度与训练记录：`docs/interview/interview-progress.md`
- 技术栈进阶与每日计划：`docs/interview/2026-11-29-tech-stack-advancement-plan.md`
- 实验和压测证据：`docs/evidence/`
- 部署与 Runbook：`docs/deployment/`
- 旧版本快照：`docs/archive/current-2026-11-26/`
- 历史设计和计划：`docs/archive/`、`docs/superpowers/`

## 维护约定

1. `docs/current` 只保留可照着实现和照着面试的现行文档。
2. 已过期版本移入 `docs/archive/current-YYYY-MM-DD/`，不直接删除历史。
3. 实验数字、压测和失败证据放 `docs/evidence`，不在现行文档里反复复制。
4. 未实现能力只能写“后续方向/设计”，不能写成已上线。
5. 涉及模型、Prompt、索引、评测阈值时，必须写清版本和来源边界。
