# 供应商/端点级轻量韧性设计

## 目标与边界

在 Python `ai-module` 内引入进程内、端点级的轻量熔断与 Failover，不改变 Java 线程池、SSE 协议、LangGraph 节点图或 interrupt/checkpoint 语义。

## 架构

核心模块 `core/provider_resilience.py` 负责：

- `EndpointKey(base_url, model)` 作为隔离键。
- `EndpointCircuitBreaker` 维护 COUNT_BASED 窗口、三态状态机和半开探针。
- 错误分级、`Retry-After` 解析、指数上限与 Jitter 退避。
- `CircuitBreakerRegistry` 提供共享实例、放行决定和全候选 OPEN 时的强制探针。

`core/agent.py` 保留现有 `_attempt_plan()` 和两层调用循环；每次尝试前向注册表申请放行，调用结束后记录成功/失败/忽略。流式以首个非空正文的到达时间作为 TTFT；一旦已吐字，异常只记录并终止。

`mimo_client.py` 为 `VisionClient` 增加兼容的 fallback 链和同一注册表。图片只编码一次，每个供应商分别查询缓存、重试和记录熔断结果。

## 数据流

1. 构造候选端点链，主端点优先，备用端点去重。
2. 申请断路器放行：
   - CLOSED：放行。
   - OPEN 且未冷却：跳过，直接扫描下一端点。
   - 冷却到期：进入 HALF_OPEN，限量放行探针。
3. 调用成功：记录成功及耗时/TTFT，慢调用超阈值计入慢调用率。
4. 调用失败：按错误类记录失败、立即打开或忽略。
5. 首 Token 前可继续同端点重试或切换备用；首 Token 后只终止。
6. 所有候选都 OPEN 时，挑选最早冷却的端点强制放行一次，并记录结构化日志。

## 状态机

- CLOSED：累计至少 `minimum_calls` 后，失败率或慢调用率达到阈值即进入 OPEN。
- OPEN：冷却期内拒绝；到期后进入 HALF_OPEN。
- HALF_OPEN：最多放行 `half_open_calls` 个探针；全部成功回 CLOSED，任一失败回 OPEN。
- 401/402/403 无视最小样本数，立即强制 OPEN。
- 400/422/StreamCancelled 不写入窗口，不触发重试/Failover。

## 兼容与可测试性

- 新参数均追加为可选参数，现有 `Agent(...)` 和 `VisionClient("opendesign")` 调用保持可用。
- Agent/Vision 支持注入 breaker registry、clock 和 sleep 函数。
- 所有窗口、冷却和退避测试使用假时钟或确定性随机源。
- 不使用 `server.py`、`assistant_graph.py` 或 Java 文件承载改动。
