# 全链路 TraceId 与流式指标修复证据

> 日期：2026-11-29
> 执行文档：`docs/superpowers/plans/2026-11-29-traceid-full-chain-remediation.md`
> 结论：审查列出的 4 个 Important 缺口与 1 个 Medium 缺口均已修复；自动化定向测试、Python 非外部依赖全量测试、Java 全量测试通过。

## 1. 修复结果

| 审查缺口 | 修复 | 验证 |
|---|---|---|
| Python Outbox Relay 未写 `X-Trace-Id` | `build_message()` 把 TraceId 持久化到内部消息体；Relay 从 outbox payload 恢复并写入 RabbitMQ `BasicProperties.headers` | `test_enqueue_persists_current_trace_id_in_request_and_outbox`、`test_relay_forwards_persisted_trace_id_to_publisher`、`test_rabbit_publisher_writes_trace_header` |
| Python ResultConsumer 未读取回执 Header | `ResultConsumer.handle_message()` 从 Header 恢复 Trace 上下文；缺 Header 时依次回落消息体 `traceId`、`requestId` | `test_result_consumer_restores_header_trace_during_apply`、`test_result_consumer_falls_back_to_request_id_without_header`、`test_result_consumer_logs_failure_inside_trace_context` |
| Recoverer 在 MDC 清理后才发 FAILED | `RabbitConfig` 的 `MessageRecoverer` 从 Header/body/requestId 恢复 TraceId，并在 `TraceContext.runWithTrace()` 内发送失败回执 | `RabbitConfigTraceTest` 两条测试 |
| Python 子 Logger 与真实格式没有 TraceId | 全局 LogRecordFactory 注入 `trace_id`；root/现存 Handler 统一挂 Filter 并包装 Formatter；FastAPI lifespan 与 MQ worker 启动时重新安装 | `test_child_logger_record_has_trace_id_without_parent_filter`、`test_install_trace_logging_formatter_emits_trace_id` |
| Python 线程池丢失 ContextVar | 统一使用 `wrap_callable()` / `submit_with_context()`；覆盖 `_run_blocking`、任务草稿、候选探测线程 | `test_assistant_thread_trace.py` 三条测试 + `test_submit_with_context_propagates_to_thread_pool` |
| SSE 排队取消漏计、Timer 不含排队时间 | `StreamObservation` 在 `submit()` 前启动并原子地只结束一次；拒绝、取消、成功、失败统一计数 | `AiServiceObservabilityTest`、`AiServiceStreamCancellationTest` |
| 重复 `UPLOAD_DIR.mkdir()` | 删除重复调用，仅保留一次 | 源码检索确认 |

## 2. MQ TraceId 传递契约

### Python -> Java 建单消息

```json
{
  "requestId": "req-...",
  "userId": 1,
  "sessionId": "sess-...",
  "traceId": "请求入口的 X-Trace-Id",
  "category": "fire/fire_lane_blocked"
}
```

同时 RabbitMQ 消息属性包含：

```text
X-Trace-Id: 请求入口的 X-Trace-Id
```

Java 消费优先级：

```text
RabbitMQ Header -> 消息体 traceId -> requestId 兜底
```

### Java -> Python 结果回执

成功消费与重试耗尽失败回执均从当前消费上下文读取 TraceId，并写回：

```text
X-Trace-Id: 原建单消息 TraceId
```

Python ResultConsumer 恢复该 TraceId 后更新 `ai_hazard_create_request`，异常日志同样携带该 TraceId。

## 3. 验证命令与结果

### Python 定向测试

```text
python -m pytest tests/test_trace_context.py tests/test_hazard_create_queue.py tests/test_assistant_thread_trace.py -q
45 passed in 0.93s
```

### Python 非外部依赖全量回归

```text
python -m pytest -q --ignore=tests/test_memory_store.py
1110 passed, 3 skipped, 6 subtests passed in 220.44s
```

### 真实 MySQL 集成测试

通过 SSH 隧道把远端仅监听 `127.0.0.1:3306` 的 MySQL 映射到本机 `13306`，使用仓库实际 `.env` 凭据和真实 `ai_historical_analysis` 表执行。

```text
$env:DB_HOST='127.0.0.1'
$env:DB_PORT='13306'
python -m pytest tests/test_memory_store.py -q
13 passed in 612.08s
```

测试使用固定测试用户 `990001/990002`，原 fixture 的删除清理逻辑完整执行，没有跳过测试或吞掉数据库错误。

### Python 全量测试（真实 MySQL）

```text
$env:DB_HOST='127.0.0.1'
$env:DB_PORT='13306'
python -m pytest -q
1123 passed, 3 skipped, 6 subtests passed in 805.86s
```

### 真实 RabbitMQ Broker Header 往返

通过同一 SSH 隧道把远端 RabbitMQ `127.0.0.1:5672` 映射到本机 `15672`，执行当前工作区 `RabbitPublisher.publish()`，发布到生产 Exchange `safety.hazard` 下唯一的临时队列，避免消费或修改业务队列。

```text
exchange: safety.hazard
temporary queue: codex.trace.roundtrip.025e1122b531
published X-Trace-Id: trace-broker-025e1122b531
received X-Trace-Id: trace-broker-025e1122b531
body preserved: true
临时队列残留检查: 0
SSH 隧道: 已关闭
```

此验证证明真实 RabbitMQ Broker 能原样承载 `RabbitPublisher` 写入的 `X-Trace-Id` Header。

### Java 全量测试

```text
mvn clean test
BUILD SUCCESS
51 个 Surefire 报告文件，188 tests，0 failures，0 errors，0 skipped
```

### 差异检查

```text
git diff --check
```

无空白字符错误。

## 4. 代码变更清单

Python：

- `ai-module/core/trace.py`
- `ai-module/tools/hazard_create_queue.py`
- `ai-module/core/assistant_graph.py`
- `ai-module/server.py`
- `ai-module/hazard_create_worker.py`
- `ai-module/tests/test_trace_context.py`
- `ai-module/tests/test_hazard_create_queue.py`
- `ai-module/tests/test_assistant_thread_trace.py`

Java / POJO：

- `safety-pojo/src/main/java/com/safety/pojo/dto/HazardCreateMessage.java`
- `safety-web/src/main/java/com/safety/web/config/TraceContext.java`
- `safety-web/src/main/java/com/safety/web/config/TraceIdFilter.java`
- `safety-web/src/main/java/com/safety/web/config/RabbitConfig.java`
- `safety-web/src/main/java/com/safety/web/service/HazardCreateConsumer.java`
- `safety-web/src/main/java/com/safety/web/service/HazardCreateResultPublisher.java`
- `safety-web/src/main/java/com/safety/web/service/AiService.java`
- `safety-web/src/main/resources/application.yml`
- `safety-web/src/test/java/com/safety/web/config/RabbitConfigTraceTest.java`
- `safety-web/src/test/java/com/safety/web/config/TraceContextAndFilterTest.java`
- `safety-web/src/test/java/com/safety/web/service/HazardCreateTraceTest.java`
- `safety-web/src/test/java/com/safety/web/service/AiServiceObservabilityTest.java`
- `safety-web/src/test/java/com/safety/web/service/AiServiceStreamCancellationTest.java`

## 5. 验收边界

本次自动化与真实环境验证证明：

- MQ 去程 Header 与 outbox 持久化 TraceId 一致；
- 真实 RabbitMQ Broker 原样投递 `X-Trace-Id` Header；
- Java 失败回执发送期间 MDC 有效；
- Python ResultConsumer 能恢复 Java 回执 Header；
- 业务子 Logger 与线程池保留 TraceId；
- SSE 拒绝、取消、成功路径的 Counter/Timer 单次计数且 Timer 包含排队时间；
- 真实 MySQL 下 Python 全量测试通过。

未在本轮执行：

- 在线上 Java 服务中创建一条真实业务隐患并跨服务观察同一 TraceId（会写入业务表，需单独授权测试数据）；
- 真实 Prometheus/Micrometer 后端的抓取验证；
- 部署和线上重启；
- Git 暂存、提交、推送。

临时 RabbitMQ 队列、测试数据清理和 SSH 隧道均已清理；没有部署或提交业务改动。
