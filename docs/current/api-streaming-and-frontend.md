# API、SSE 与前端契约

> 状态：current
> 最后核对：2026-11-26
> 事实来源：`AiController.java`、`AiService.java`、`server.py`、`core/assistant_graph.py`、前端契约补丁与测试。

## 1. 主链路

```text
浏览器 POST /api/ai/assistant/stream
 -> AiController.assistantStream
 -> Java 生成/回填 session_id，响应头 X-Session-Id
 -> AiService 创建 SseEmitter(300s)
 -> 有界线程池异步 rest.execute 调 Python
 -> Python /api/ai/assistant/stream
 -> LangGraph 逐行输出 data:{...}
 -> Java 读取 data: 行并 emitter.send
 -> 浏览器收到 SSE
```

Java 不直接暴露 Python；Java 调 Python 时使用内部令牌 `X-Internal-Token`。

## 2. 请求字段

| 字段 | 说明 |
|---|---|
| `message` | 用户文本，与图片至少一个 |
| `session_id` | 会话 ID；缺失时 Java 生成并通过 `X-Session-Id` 回填 |
| `selected_major_code` | 首轮大类提示，多选用逗号拼接；锁定后无效 |
| `interrupt_reply` | 确认卡片的 JSON 字符串 |
| `file` | 可选图片，走 multipart 分支 |

## 3. SSE 事件

统一格式：

```text
data: {"type":"<kind>","content":<payload>}\n\n
```

| type | 内容 |
|---|---|
| `status` | 节点级进度文案，单轮替换显示，最长 24 字 |
| `taxonomy` | 分类、锁定大类、越界、危险、缺失等状态 |
| `chunk` | 报告/回答/追问正文 token |
| `interrupt` | 确认建单或追问地址，含 `request_id` 和草稿 |
| `task_accepted` | 建单已受理，但 Java 尚未保证落库 |
| `done` | 本轮结束 |
| `error` | 本轮错误 |

前端只渲染后端事件，不在前端重复维护 node→文案映射。

## 4. interrupt 与 requestId

`interrupt` 有两种：

- `confirm_create_task`：报告后询问是否建单；含问题、隐患、地址、`request_id`、草稿。
- `ask_address`：用户已同意但缺地址；同一 `request_id`。

用户下一轮在同一 `session_id` 回传：

```json
{
  "decision": "confirm",
  "request_id": "稳定值",
  "draft": {
    "categoryList": ["fire/fire_water_abnormal"],
    "address": "...",
    "description": "...",
    "severity": 1,
    "longitude": 117.63,
    "latitude": 26.26,
    "image_file_id": 123
  }
}
```

规则：

- `request_id` 必须原样回传，前端不能重新生成。
- 后端校验它与 checkpoint 一致。
- 草稿大类必须在会话锁定范围内。
- 服务端重新校验用户、会话、地址、类别、文件归属和状态。
- `accepted` 只说明 request + outbox 已落库，不代表工单已创建。

## 5. 状态轮询

- Python 维护 `ai_hazard_create_request`。
- Java 对外提供 `GET /api/hazard/requests/{requestId}`，内部代理 Python 查询。
- 前端按 `requestId` 轮询到 `SUCCESS/FAILED`，不要自行推断落库成功。
- Python 对账使用 Java 内部 `GET /api/hazard/ai/requests/{requestId}`。

## 6. 并发、取消与背压

- Java 流式线程池：核心 8、最大 8、队列 32、AbortPolicy。
- 队列满抛 `AiStreamBusyException`，对外转为 429/过载响应。
- `SseEmitter` 是浏览器连接句柄；后台线程负责读取 Python 再 `send`。
- `onCompletion/onTimeout/onError` -> `StreamCancellation` -> 取消 Future、关闭上游响应。
- Python 检索、模型流和节点执行检查 `CancellationToken`。
- 同一 `userId:sessionId` 做单飞锁，并发 turn 返回 409。

## 7. Nginx 与断线

- SSE 反代需关闭响应缓冲并配置足够读超时。
- 当前没有面向浏览器的 Last-Event-ID 重放协议。
- sessionId 丢失会导致 interrupt 无法恢复。
- 后续断线续传需要事件 ID、可重放缓冲和幂等 turn。

## 8. 前端补丁

- `patches/hazard-multi-category-frontend-patch.md`
- `patches/ai-multi-hazard-frontend-patch.md`
- `patches/ai-hazard-create-mq-frontend-patch.md`

前端源码不在当前仓库，补丁文档用于部署/协作。
