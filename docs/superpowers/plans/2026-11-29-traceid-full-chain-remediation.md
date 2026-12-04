# 全链路 TraceId 与流式指标修复执行文档

> 状态：已执行；验收证据见 `docs/evidence/2026-11-29-traceid-full-chain-remediation.md`
> 日期：2026-11-29
> 审查输入：`NOT READY` 复核结论（2 个 P1 MQ 缺口、2 个 P1 Python 日志/线程缺口、1 个 P2 流式指标缺口、1 个 Minor 清理项）
> 执行原则：先红后绿；任何一项 Stop Gate 未通过都不得宣称“全链路 TraceId 已完成”

## Goal

把同一请求的 `X-Trace-Id` 贯穿 Java HTTP/SSE、Python AI、Python Outbox、RabbitMQ 建单消息、Java 消费与结果回执、Python 结果消费，并让 Python 业务子 Logger 与所有生产线程池都能读取同一 TraceId；同时修正 SSE 指标对排队取消和排队耗时的统计语义。

## Architecture

TraceId 在 Java Web 入口生成/校验后写入 MDC；Java 调 Python 时透传到 `X-Trace-Id`，Python 用 ContextVar 保存。Python 建单时把 TraceId 持久化到 outbox 消息体的 `traceId` 字段，Relay 发布时再写入 RabbitMQ Header，保证进程重启和重试后仍能恢复。Java 消费 Header 并回写结果 Header；Python ResultConsumer 恢复 Header 上下文后再更新状态。线程池统一通过 ContextVar 快照包装提交，日志通过全局 LogRecordFactory 与 Handler Formatter 输出 `trace_id`。

## Tech Stack

- Python 3.13、`contextvars`、`logging`、`pika`、pytest
- Java 21、Spring Boot、Spring AMQP、SLF4J MDC、Micrometer、JUnit 5、Mockito
- Vue 前端不在本修复范围内

## Global Constraints

- 不修改隐患分类、路由、Prompt、报告生成规则和建单业务语义。
- 不连接真实 RabbitMQ 做自动化测试；用可注入 Publisher、消息属性和 Recoverer 单元测试验证 Header 往返。
- 不把 TraceId 写入 URL、响应正文或任何敏感字段；只允许 Header、MDC、ContextVar 和内部 MQ 消息体 `traceId`。
- TraceId 统一使用 `^[A-Za-z0-9_-]{1,64}$` 白名单；非法值生成 16 位短 UUID。
- `traceId` 是内部观测字段，不属于用户业务 payload；Java DTO 必须显式接收，禁止依赖 ObjectMapper 的未知字段容错。
- 保持现有 SSE 成功/失败/拒绝/取消事件协议不变。
- `frontend/.env.production.local`、`tmp/` 不得读取、修改或提交。
- 未经用户明确要求，不执行 `git add`、`git commit`、`git push`。
- 每项修复必须先写失败测试并确认失败原因，再写最小实现。

---

## Stop Gates

以下任一条件出现，立即停止后续实现并记录证据：

1. Python MQ Header 单元测试无法证明“发布消息 Header == 入队 TraceId”。
2. Java MessageRecoverer 测试中，`publisher.failed()` 执行时 MDC 为空，或回执 Header 不等于输入消息 Header。
3. 真实子 Logger（例如 `safety.ai.hazard_queue`、`core.assistant_graph`）用含 `%(trace_id)s` 的 Formatter 仍抛 `ValueError`。
4. `_run_blocking`、任务草稿线程、候选探测线程任一路径返回 `-` 而不是调用方 TraceId。
5. SSE 指标测试出现一次请求累计 0 次或 2 次 Counter/Timer。
6. 全量 Python、Java 测试或 `git diff --check` 失败。

---

## File Structure

### Python

- Modify: `ai-module/core/trace.py` — 统一 TraceId 生成、上下文管理、线程池包装、全局日志注入。
- Modify: `ai-module/tools/hazard_create_queue.py` — Outbox 持久化 TraceId、MQ 发布 Header、ResultConsumer 恢复上下文。
- Modify: `ai-module/server.py` — 线程池上下文、生命周期日志初始化、移除重复 mkdir。
- Modify: `ai-module/core/assistant_graph.py` — 任务草稿和候选探测线程池上下文。
- Modify: `ai-module/hazard_create_worker.py` — worker 启动时安装 Trace 日志。
- Test: `ai-module/tests/test_trace_context.py`
- Test: `ai-module/tests/test_hazard_create_queue.py`
- Test: `ai-module/tests/test_assistant_thread_trace.py`

### Java

- Modify: `safety-pojo/src/main/java/com/safety/pojo/dto/HazardCreateMessage.java` — 显式接收消息体 `traceId`。
- Modify: `safety-web/src/main/java/com/safety/web/config/TraceContext.java` — 提供带上下文执行/恢复工具。
- Modify: `safety-web/src/main/java/com/safety/web/config/RabbitConfig.java` — Recoverer 恢复 Header TraceId 后再发送 FAILED。
- Modify: `safety-web/src/main/java/com/safety/web/service/HazardCreateConsumer.java` — Header 优先、消息体其次、requestId 最后兜底。
- Modify: `safety-web/src/main/java/com/safety/web/service/AiService.java` — SSE 观测从提交前开始，取消/拒绝/成功/失败只记一次。
- Test: `safety-web/src/test/java/com/safety/web/config/TraceContextAndFilterTest.java`
- Test: `safety-web/src/test/java/com/safety/web/config/RabbitConfigTraceTest.java`
- Test: `safety-web/src/test/java/com/safety/web/service/HazardCreateTraceTest.java`
- Test: `safety-web/src/test/java/com/safety/web/service/AiServiceObservabilityTest.java`

---

## Task 1: Python Trace 基础设施

**Files:**
- Modify: `ai-module/core/trace.py`
- Test: `ai-module/tests/test_trace_context.py`

**Interfaces:**
- Produces: `trace_context(raw_trace_id: str | None)` context manager。
- Produces: `wrap_callable(fn)`，使用 `contextvars.copy_context()` 快照执行可调用对象。
- Produces: `submit_with_context(executor, fn, *args, **kwargs)`，返回 `Future`。
- Produces: `install_trace_logging()`，安装全局 LogRecordFactory、Handler Filter 与 Trace 前缀 Formatter。
- Preserves: `sanitize_trace_id`、`get_trace_id`、`set_trace_id`、`reset_trace_id`、`TRACE_ID_HEADER`。

- [x] **Step 1: 写失败测试**

在 `test_trace_context.py` 增加：

```python
def test_child_logger_has_trace_id_without_filter_on_parent():
    records = []

    class Capture(logging.Handler):
        def emit(self, record):
            records.append(record)

    logger = logging.getLogger("safety.ai.hazard_queue")
    handler = Capture()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    tok = set_trace_id("child-trace-1")
    try:
        logger.info("queue event")
    finally:
        reset_trace_id(tok)
        logger.removeHandler(handler)

    assert records[-1].trace_id == "child-trace-1"


def test_install_trace_logging_formatter_emits_trace_id(capsys):
    install_trace_logging()
    tok = set_trace_id("fmt-trace-1")
    try:
        logging.getLogger("core.assistant_graph").warning("planner failed")
    finally:
        reset_trace_id(tok)
    assert "trace_id=fmt-trace-1" in capsys.readouterr().err
```

- [x] **Step 2: 确认测试失败**

Run: `python -m pytest tests/test_trace_context.py -q`
Expected: 子 Logger 无 `trace_id` 属性；真实输出不含 `trace_id=fmt-trace-1`。

- [x] **Step 3: 最小实现**

实现原则：
- `logging.setLogRecordFactory` 只包装一次，创建每条记录时注入 `record.trace_id = get_trace_id()`。
- `install_trace_logging()` 对 root 及现存 Logger 的 Handler 挂 `TraceLogFilter`。
- 使用 `TraceIdFormatter(original_formatter)` 在原始格式前增加 `[trace_id=<id>]`，不得要求业务 Logger 自己挂 Filter。
- 无 root handler 时安装一个默认 StreamHandler，避免业务日志落回无格式的 `lastResort`。
- 重复调用必须幂等，不重复添加 Handler、Filter 或前缀。

- [x] **Step 4: 运行通过测试**

Run: `python -m pytest tests/test_trace_context.py -q`
Expected: PASS，且 `logging.getLogger("core.assistant_graph")` 等真实子 Logger 可被 `%(trace_id)s` 格式化。

---

## Task 2: Python Outbox/RabbitMQ/ResultConsumer 闭环

**Files:**
- Modify: `ai-module/tools/hazard_create_queue.py`
- Test: `ai-module/tests/test_hazard_create_queue.py`

**Interfaces:**
- `build_message(..., trace_id: str | None = None)` 生成包含 `traceId` 的消息体。
- `Publisher.publish(routing_key, body, trace_id=None)`。
- `RabbitPublisher.publish(...)` 写入 `BasicProperties(headers={"X-Trace-Id": trace_id})`。
- `ResultConsumer.handle_message(body: bytes, trace_id: str | None) -> dict`，在 Trace 上下文中执行 `apply_result`，返回解析后的 payload。
- 缺 Header 时回落顺序：消息体 `traceId` → `requestId`。

- [x] **Step 1: 写失败测试**

覆盖四条断言：
1. `enqueue_hazard_create` 落库 payload 与 outbox payload 都含调用方 TraceId。
2. `RelayWorker` 把 payload 的 `traceId` 传给 `Publisher.publish`，FakePublisher 记录三元组。
3. `RabbitPublisher.publish` 的 `BasicProperties.headers` 含 `X-Trace-Id`。
4. `ResultConsumer.handle_message` 中 `apply_result` 与异常日志均看到同一 TraceId；无 Header 时回落 `requestId`。

示例：

```python
def test_relay_forwards_persisted_trace_id():
    row = (1, "req-x", '{"requestId":"req-x","traceId":"trace-mq-1"}', 0)
    pub = FakePublisher()
    q.RelayWorker(pub).run_once(connect=lambda: FakeConn(claimable=[row]))
    assert pub.calls == [(q.HAZARD_CREATE_ROUTING_KEY,
                          '{"requestId":"req-x","traceId":"trace-mq-1"}',
                          "trace-mq-1")]
```

- [x] **Step 2: 确认测试失败**

Run: `python -m pytest tests/test_hazard_create_queue.py -q`
Expected: `traceId` 不在消息体、FakePublisher 收到 2 个参数、ResultConsumer 无独立可测 Handler。

- [x] **Step 3: 最小实现**

- `enqueue_hazard_create()` 使用 `get_trace_id()`；默认 `-` 时调用 `sanitize_trace_id(None)` 生成 TraceId。
- `build_message()` 把 `traceId` 写入内部消息体。
- Relay 解析 payload 的 `traceId`，发布时传 Header；解析失败只影响 Trace，不影响消息投递，回落 `request_id`。
- `ResultConsumer.handle_message()` 用 `trace_context(trace_id or payload.traceId or payload.requestId)` 包裹 `apply_result`。
- `_on_message` 从 `properties.headers` 读取 `X-Trace-Id`，异常日志必须在上下文中执行。
- 向后兼容旧 outbox：无 `traceId` 时回落 `requestId`。

- [x] **Step 4: 运行通过测试**

Run: `python -m pytest tests/test_hazard_create_queue.py -q`
Expected: PASS。

---

## Task 3: Java MQ 消息与失败回执

**Files:**
- Modify: `safety-pojo/src/main/java/com/safety/pojo/dto/HazardCreateMessage.java`
- Modify: `safety-web/src/main/java/com/safety/web/config/TraceContext.java`
- Modify: `safety-web/src/main/java/com/safety/web/config/RabbitConfig.java`
- Modify: `safety-web/src/main/java/com/safety/web/service/HazardCreateConsumer.java`
- Test: `safety-web/src/test/java/com/safety/web/service/HazardCreateTraceTest.java`
- Test: `safety-web/src/test/java/com/safety/web/config/RabbitConfigTraceTest.java`

**Interfaces:**
- `HazardCreateMessage.traceId: String`。
- `TraceContext.runWithTrace(String rawTraceId, Runnable task)`：保存旧 MDC、设置清洗后 TraceId、`finally` 恢复。
- `HazardCreateConsumer` 的生效 TraceId 顺序：Header → `msg.traceId` → `requestId`。
- `MessageRecoverer` 在 `publisher.failed()` 调用期间必须持有所属消息 TraceId。

- [x] **Step 1: 写失败测试**

1. `consumerTraceHeaderWinsOverBodyAndRequestId`。
2. `consumerFallsBackToBodyTraceWhenHeaderMissing`。
3. `recovererKeepsMdcDuringFailedResultPublishAndRestoresItAfterward`：
   - 原始消息 Header 为 `mq-failed-777`；
   - mock publisher 在 `failed()` 内断言 MDC = `mq-failed-777`；
   - 断言 Recoverer 抛 `AmqpRejectAndDontRequeueException` 后 MDC 恢复为调用前值。
4. Publisher 测试断言结果消息 Header 为当前 TraceId。

- [x] **Step 2: 确认测试失败**

Run: `mvn -pl safety-web -am -Dtest=HazardCreateTraceTest,RabbitConfigTraceTest -Dsurefire.failIfNoSpecifiedTests=false test`
Expected: Recoverer 路径中 MDC 为 null；消息体回落字段不存在。

- [x] **Step 3: 最小实现**

- DTO 增加 `private String traceId;`。
- 消费逻辑使用 `TraceContext.runWithTrace(effectiveTrace, ...)` 或等价 `try/finally`，保留现有 MDC 隔离语义。
- Recoverer 读取 Header；缺失时读取 body `traceId`；两者都缺失才用 `requestId`。
- Recoverer 用 `TraceContext.runWithTrace(effectiveTrace, () -> publisher.failed(...))` 包裹发送。
- 回执 Publisher 不改变业务接口，继续从当前 MDC 写 `X-Trace-Id`。

- [x] **Step 4: 运行通过测试**

Run: `mvn -pl safety-web -am -Dtest=HazardCreateTraceTest,RabbitConfigTraceTest,HazardCreateResultPublisherTest -Dsurefire.failIfNoSpecifiedTests=false test`
Expected: PASS。

---

## Task 4: Python 所有生产线程池传播 ContextVar

**Files:**
- Modify: `ai-module/server.py`
- Modify: `ai-module/core/assistant_graph.py`
- Test: `ai-module/tests/test_trace_context.py`
- Test: `ai-module/tests/test_assistant_thread_trace.py`

**Interfaces:**
- `_run_blocking()` 在工作线程内读取调用协程的 TraceId。
- `_submit_task_draft()` 在工作线程内读取调用图节点的 TraceId。
- `_collect_retrieval_scores()` 的候选探测线程读取调用节点 TraceId。

- [x] **Step 1: 写失败测试**

```python
def test_run_blocking_preserves_contextvar():
    async def scenario():
        tok = set_trace_id("img-trace-1")
        try:
            return await server._run_blocking(get_trace_id)
        finally:
            reset_trace_id(tok)

    assert asyncio.run(scenario()) == "img-trace-1"


def test_candidate_probe_threads_preserve_context(monkeypatch):
    tok = set_trace_id("probe-trace-1")
    try:
        monkeypatch.setattr(ag, "PROBE_TOP1_SCORE", True)
        monkeypatch.setattr(ag, "_pending_probes", lambda state: [
            ("fire", "case", "q1", "tb_hazard_case"),
            ("traffic", "case", "q2", "tb_hazard_case"),
        ])
        monkeypatch.setattr(ag, "_probe_top1_score", lambda *args: get_trace_id())
        assert ag._collect_retrieval_scores({}) == {
            "fire": {"case": "probe-trace-1"},
            "traffic": {"case": "probe-trace-1"},
        }
    finally:
        reset_trace_id(tok)


def test_task_draft_thread_preserves_context(monkeypatch):
    tok = set_trace_id("draft-trace-1")
    try:
        monkeypatch.setattr(ag, "build_task_draft", lambda state, cancellation=None: get_trace_id())
        future = ag._submit_task_draft({}, None)
        assert future.result(timeout=2) == "draft-trace-1"
    finally:
        reset_trace_id(tok)
```

- [x] **Step 2: 确认测试失败**

Run: `python -m pytest tests/test_trace_context.py tests/test_assistant_thread_trace.py -q`
Expected: 三个路径均返回 `-`；若出现 `TypeError` 说明提取函数尚未建立，先修测试到正确失败。

- [x] **Step 3: 最小实现**

- `server._run_blocking` 使用 `loop.run_in_executor(_IMAGE_EXECUTOR, wrap_callable(fn), *args)`。
- `assistant_graph.report` 通过新增 `_submit_task_draft(state, config)` 调用 `submit_with_context`。
- `_collect_retrieval_scores` 的 `pool.submit` 改为 `submit_with_context(pool, _probe_top1_score, ...)`。
- 不修改 `ThreadPoolExecutor` 数量、队列或取消语义。

- [x] **Step 4: 运行通过测试**

Run: `python -m pytest tests/test_trace_context.py tests/test_assistant_thread_trace.py -q`
Expected: PASS。

---

## Task 5: SSE 指标覆盖排队取消与总耗时

**Files:**
- Modify: `safety-web/src/main/java/com/safety/web/service/AiService.java`
- Test: `safety-web/src/test/java/com/safety/web/service/AiServiceObservabilityTest.java`

**Interfaces:**
- `StreamObservation` 在 `streamExecutor.submit()` 前启动，`finish(outcome)` 至多一次。
- `StreamCancellation.cancel()` 若任务尚未开始，记录 `cancelled`。
- `ai.stream.duration` 从提交前开始计时，包含线程池排队时间。
- 每个请求只能产生一次 `ai_stream_requests_total{endpoint,outcome}` 和一次 Timer。

- [x] **Step 1: 写失败测试**

1. 拒绝提交：outcome=`rejected` 计数恰为 1。
2. 正常流：outcome=`success` 计数恰为 1。
3. 排队期间取消：工作 Runnable 尚未执行，outcome=`cancelled` 计数恰为 1。
4. 自定义 Executor 延迟 100ms 后执行，Timer 总耗时 >= 100ms。

- [x] **Step 2: 确认测试失败**

Run: `mvn -pl safety-web -am -Dtest=AiServiceObservabilityTest -Dsurefire.failIfNoSpecifiedTests=false test`
Expected: 排队取消计数为 0；Timer 不含排队时间。

- [x] **Step 3: 最小实现**

- 每次 `assistantStream`/`analyzeStream` 提交前创建 `StreamObservation`。
- `submitStreamTask` 拒绝时调用 `observation.finish("rejected")`。
- `StreamCancellation` 持有 observation，取消时 `finish("cancelled")`。
- `executeSseStream` 只负责业务结果和 `finish(outcome)`，不再自行创建 Timer。
- 用 `AtomicBoolean` 保证只结束一次。

- [x] **Step 4: 运行通过测试**

Run: `mvn -pl safety-web -am -Dtest=AiServiceObservabilityTest -Dsurefire.failIfNoSpecifiedTests=false test`
Expected: PASS，所有 outcome 单次计数。

---

## Task 6: 启动接线、清理与最终验收

**Files:**
- Modify: `ai-module/server.py`
- Modify: `ai-module/hazard_create_worker.py`
- Test: `ai-module/tests/test_trace_context.py`

- [x] **Step 1: 启动接线**

- FastAPI lifespan 开始时调用 `install_trace_logging()`，确保 uvicorn 已创建 Handler 后仍安装 Trace Formatter。
- `hazard_create_worker.py` 在 `basicConfig` 后调用 `install_trace_logging()`。
- 删除 `server.py` 重复的 `UPLOAD_DIR.mkdir(exist_ok=True)`，保留一次。

- [x] **Step 2: Python 定向回归**

Run: `python -m pytest tests/test_trace_context.py tests/test_hazard_create_queue.py tests/test_assistant_thread_trace.py -q`
Expected: PASS。

- [x] **Step 3: Python 全量回归**

Run: `python -m pytest -q`
Expected: 0 failed；skip 必须有既有原因。

- [x] **Step 4: Java 全量回归**

Run: `mvn clean test`
Expected: `BUILD SUCCESS`，0 failures，0 errors。

- [x] **Step 5: 差异与工作区检查**

Run: `git diff --check; git status --short`
Expected: 无 whitespace 错误；新增测试和源码均可见，不使用 `git commit -a` 漏掉未跟踪文件。

- [x] **Step 6: 证据归档**

创建 `docs/evidence/2026-11-29-traceid-full-chain-remediation.md`，记录：
- 5 个审查缺口的修复前后证据；
- 定向测试与全量测试命令、通过数量；
- MQ 消息字段/Header 示例；
- 仍属边界外的事项（例如真实 RabbitMQ 集群断线演练、Micrometer 后端实际抓取）。

---

## Acceptance Matrix

| 审查项 | 通过条件 |
|---|---|
| RabbitMQ 去程 | Outbox 持久化 `traceId`，Relay 发布 Header 等于入队 TraceId |
| RabbitMQ 回程 | Java 回执 Header 被 Python ResultConsumer 恢复，状态更新与异常日志同 TraceId |
| 失败回执 | Recoverer 调用 `publisher.failed()` 时 MDC 非空，发送后恢复原值 |
| Python 日志 | 子 Logger、根 Handler、真实格式均输出 `trace_id` |
| Python 线程 | `_run_blocking`、任务草稿、候选探测均保留 ContextVar |
| SSE 指标 | 接受、拒绝、取消、成功、失败均只计一次；Timer 从提交前计时 |
| 回归 | Python 全量、Java 全量、`git diff --check` 全部通过 |

## 明确不做

- 不引入 OpenTelemetry 或外部 APM。
- 不为本次改动重写日志框架或改动现有业务日志内容。
- 不新增真实 RabbitMQ/MySQL 依赖到单元测试。
- 不提交、不推送、不部署，除非用户另行明确授权。


