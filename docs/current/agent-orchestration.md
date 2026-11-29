# Agent 编排与上下文工程

> 状态：current
> 最后核对：2026-11-29
> 事实来源：`ai-module/core/assistant_graph.py::build_graph()`、`core/*`、YAML Skill、测试。

## 1. 图结构（20 节点）

```text
begin_turn
 -> skill_route
 -> understand
 -> scope_guard
 -> route
     ├─ 报告：search --Send并行--> retrieve -> evaluate_retrieval
     │                   ^                 ├─ 不达标 -> rewrite_query -> search（最多1次）
     │                   └─────────────────┴─ 达标 -> report -> after_report
     │                                                        └─ offer_task? -> task_gate
     │                                                               ├─ confirm -> submit_task -> END
     │                                                               ├─ decline -> close_task -> END
     │                                                               └─ address -> task_gate -> submit_task
     ├─ 追问：ask_slot_question -> END
     └─ 问答/旁路：boundary_reply | smalltalk_reply | answer_reply | fallback_reply -> END
         危险：emergency_guidance -> END
```

节点职责：

| 节点 | 职责 |
|---|---|
| `begin_turn` | 组装本轮输入、保存事实快照 |
| `skill_route` | 选择 active Skills，不加载正文、不调用工具 |
| `understand` | 唯一的结构化事实与决策写入者 |
| `scope_guard` | 判断范围外/危险/寒暄/模糊，越界回滚 |
| `route` | 决策到节点的纯映射 |
| `search` | 生成检索计划并按类别扇出 |
| `retrieve` | 并行执行法规与案例检索 |
| `evaluate_retrieval` | 根据结果覆盖和分数判断是否重试 |
| `rewrite_query` | 生成新的检索词，最多重试一次 |
| `report` | 生成初步/完整报告并流式输出 |
| `after_report` | 报告后预抽地址、生成稳定 requestId |
| `task_gate` | `interrupt()` 人工确认与地址追问 |
| `submit_task` | 确认后写 request + outbox |
| `close_task` | 拒绝建单收尾 |
| `boundary_reply` | 范围外回复 |
| `smalltalk_reply` | 寒暄 |
| `answer_reply` | 基于已确认事实直接回答 |
| `fallback_reply` | 无有效计划时兜底 |
| `emergency_guidance` | 正在发生的危险，优先级最高 |
| `ask_slot_question` | A 类槽位缺失时的唯一问句来源 |

## 2. 状态与 reducer

- 状态基类：`core/langgraph_state.py::AssistantState`；图扩展 `AssistantGraphState`。
- 未声明的键会被 LangGraph 丢弃，因此节点参数必须使用正确状态类型。
- `messages` 按 id 追加/覆盖并截断到 20 条。
- `category_results` 按类别浅合并；`None` 表示清空该类别。
- `dialogue_mode` 跨轮继承：`plain | preliminary | report`。
- 关键字段：`locked_majors`、`categories`、`issues`、`missing`、`slot_evidence_audit`、`next_action`、`active_skills`、`task_phase`、`address_text`、`request_id`。

模型上下文中只保留 Skill 的 code、路由来源和版本；Skill 正文、完整 Prompt、原始证据不写入 LangGraph/Redis checkpoint。

## 3. 分类与槽位

- `core/hazard_taxonomy.py` 定义 8 大类 × 33 小类。
- 大类一旦锁定，模型只能建议，不能修改；前端换大类需新会话。
- 小类只有用户主动纠正才可改。
- 槽位只保留 A/B 两类：A 类缺失阻止报告并追问；B 类缺失进入报告条件分支。
- 一条会话最多同时跟踪 `MAX_ACTIVE_HAZARDS` 条隐患，且同属锁定大类。

## 4. 证据优先的槽位校验

流程：

```text
规划器返回 value + evidence(quote, source_ref)
 -> 代码检查 quote 是否存在、source_ref 是否合法、数字是否一致
 -> grounded / weak / unverified / contradicted / echo / missing
 -> enforce 模式下弱证据批量交运行时语义复核
 -> entailed 达阈值 -> grounded_by_model
 -> contradicted 达阈值 -> rejected
 -> 超时/非法 JSON/低置信度 -> unavailable
```

关键规则：

- `source_ref` 只能引用后端分配的 `uN` / `vN`，助手自己的 `aN` 不能作为事实证据。
- 运行时复核只判断 quote 是否支持 value，标签只有 `entailed / contradicted`。
- 运行时复核复用生产 `LLM_SMALL` 槽位，不读取离线 labeler 凭据。
- `SEMANTIC_VERIFIER_MIN_CONFIDENCE` 默认 `0.85`，单次最多 5 个候选；A/B 共用阈值。
- A 类 `rejected/unavailable` 回到 `missing` 继续追问；B 类进入 `report_missing`。
- `SLOT_EVIDENCE_MODE = off | shadow | enforce`，当前默认 `shadow`。
- `qv-pseudo-v1` 伪标签实验未通过质量门禁：agreement `0.7436`、Kappa `0.5149`。不能当生产准确率。

## 5. Skill Harness

- 8 个 canonical major 各一份 `skills/<code>/SKILL.md`。
- 启动时只扫描 YAML metadata，不缓存正文。
- 路由优先级：已锁定大类 > 前端显式选择 > 视觉明确大类 > 强关键词 > metadata-only LLM > fallback。
- `active_skills` 最多 3 个；`understand` 只加载当前 Skill 正文。
- `allowed_tools` 仅用于 Harness 计算工具白名单，不进入模型 Prompt。
- 检索阶段工具为 active Skill 白名单与阶段允许工具的交集。

## 6. 检索自评与改写

- `WEAK_SCORE = 0.58`；向量最低置信度为 `RETRIEVAL_MIN_SCORE = 0.48`。
- `RETRY_MAX_ATTEMPTS = 1`；不达标最多改写一次。
- 触发条件包括无有效结果、top1 分数不足、类别覆盖不足。
- 改写只改变检索词，不改锁定大类、小类和槽位。
- `GRAPH_RECURSION_LIMIT = 60`，防止回边失控。

## 7. 人工建单闸门

- `after_report` 在 interrupt 外预抽地址并预生成 `request_id`，避免节点恢复时重复调用模型。
- `interrupt()` 保存 checkpoint，同一 session + `Command(resume=...)` 恢复时节点从头重跑。
- interrupt 前不得写数据库、发 MQ 或调用有副作用工具。
- 用户回传 `request_id` 必须与 checkpoint 内一致。
- 草稿大类必须在锁定范围内；前端限制只是体验层，服务端仍校验。
- checkpoint 缺失或状态过期时失败关闭，不能相信前端重新提交的表单。

## 8. 模型调用链

```text
文本/小模型/视觉槽位
 -> 瞬时错误重试
 -> 可选跨供应商降级
```

- 重试：超时、408/409/425/429/5xx、连接中断。
- 不重试：400/401/403。
- 流式只在尚未输出任何 token 时降级；已输出后重试会重复正文。
- 只读取 `delta.content`，不把 `reasoning_content` 写入正文。

## 9. 代码入口

```text
core/assistant_graph.py        图与节点
core/langgraph_state.py        状态与 reducer
core/dialogue_understanding.py 结构化计划
core/dialogue_policy.py        确定性 next-action
core/skill_registry.py         Skill metadata/正文加载
core/skill_router.py           大类路由
core/uncertainty.py            证据、范围、危险否决
core/semantic_verifier.py      运行时弱槽位复核
core/stream_guard.py           SSE 正文约束
```
