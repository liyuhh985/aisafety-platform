# 供应商/端点级轻量韧性改造任务契约

## 目标

- 在 `ai-module` 内实现端点级三态熔断、错误分级、带抖动的瞬时错误退避，以及首 Token 前的供应商 Failover。
- 复用同一套韧性引擎覆盖文本/流式 LLM 与视觉调用，同时保持 Java `8+32` 线程池、SSE `data:` 协议和现有图编排不变。

## 验收标准

- [x] `EndpointCircuitBreaker` 按 `(base_url, model)` 隔离，具备 `CLOSED/OPEN/HALF_OPEN`、COUNT_BASED 窗口、最低样本数、失败率/慢调用率双阈值、半开限量探针和线程安全。
- [x] 400/422/StreamCancelled 不计失败且不触发重试；401/402/403 立即打开当前端点并跳到备用；408/429/5xx/Timeout/ConnectionError 可退避重试。
- [x] 退避使用指数上限 + Equal/Full Jitter，并优先采纳数字型 `Retry-After`，测试不依赖真实睡眠。
- [x] 全部候选端点 OPEN 时可选择最早冷却端点或主端点执行一次有日志的强制探针，避免永久假死。
- [x] 流式 LLM 在 `emitted=False` 时允许重试/Failover；一旦 `emitted=True` 后断流，只记录结果并终止，不重放、不切换备用。
- [x] `VisionClient` 兼容 `VisionClient("opendesign")`，支持可选/按配置的 fallback 链，并对主备使用同一熔断注册表。
- [x] 新增环境变量默认值可在无 `.env`、无外部网络时直接 import。
- [x] 新测试覆盖指定场景，并通过 `OPENDESIGN_API_KEY=ci-dummy MIMO_API_KEY=ci-dummy python -m pytest -q --ignore=tests/test_memory_store.py`。
- [x] 不修改 `server.py` SSE 契约、`assistant_graph.py` 20 节点结构、interrupt/checkpoint、recursion_limit 或任何 Java 文件。

## 本次不做什么

- 不修改 Java `8+32` 线程池、Java 熔断、Micrometer 或前端 SSE 解析。
- 不重构无关 Agent、检索、图节点或数据库逻辑。
- 不引入 Resilience4j、Tenacity 或其他重型第三方运行时依赖。
- 不增加跨进程熔断状态、Redis 共享熔断或 Last-Event-ID 重放。

## 约束

- 仅使用 Python 标准库实现熔断核心，复用现有 `requests`。
- TDD：先写失败测试并确认因功能缺失而失败，再写最小实现。
- 所有熔断窗口、冷却期与退避测试注入假时钟/确定性随机源，不硬睡。
- 保持现有调用方兼容；视觉主键缺失仍按原逻辑明确报错，备用键不可用则跳过。
- 不通过修改测试、Linter 或构建配置来降低标准。

## 停止条件

- 上述验收标准全部有自动化证据。
- 指定 pytest 全量命令零回归。
- 只读验证子代理给出结论、命令/退出码、关键失败、验收项和证据路径。
- 完成报告写入 `.workflow/evidence/`，项目状态与下一步更新完毕。
- 若同一验证失败连续三轮无法解决，停止自动循环并要求用户决策。

## 验证方式

- 定向命令：`python -m pytest -q tests/test_provider_resilience.py`
- 全量命令（`ai-module/`）：设置 `OPENDESIGN_API_KEY=ci-dummy MIMO_API_KEY=ci-dummy` 后运行 `python -m pytest -q --ignore=tests/test_memory_store.py`
- 静态边界检查：`git diff --name-only` 确认无 Java、`server.py`、`assistant_graph.py` 改动。
- 预期结果：定向与全量测试全部通过；SSE/图/Java 红线无改动；证据归档。
- 证据路径：`.workflow/evidence/2026-12-01-provider-resilience-report.md`
