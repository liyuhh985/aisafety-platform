# Provider Resilience 完成报告

## 完成情况

- 目标：在 `ai-module` 落地供应商/端点级轻量熔断、错误码分级、Jitter 退避和首 Token 前 Failover，不改 Java、SSE 和图编排。
- 分支：`codex/provider-resilience`
- 基线：`281f292`
- 提交：
  - `15cb964` feat(ai): add endpoint resilience and provider failover
  - `f9dfe0d` fix(ai): bind circuit permits to state generations
  - `3b519aa` fix(ai): preserve permits when response cleanup fails
- 完成时间：2026-12-02

## 实现内容

- 新增 `core/provider_resilience.py`：COUNT_BASED 滑动窗口、`CLOSED/OPEN/HALF_OPEN` 状态机、generation + ticket 许可、双跳闸阈值、全 OPEN 强制探针、错误分级、Equal/Full Jitter 和 `Retry-After` 解析。
- `Agent` 接入同一 Registry：OPEN 端点零等待跳过、401/402/403 立即切备用、瞬时错误退避、非流式总耗时和流式 TTFT 慢调用统计。
- 流式保持 emitted 铁律：首 Token 前允许重试/Failover；首 Token 后断流只记录并终止，不重放。
- `VisionClient` 支持 `fallback_providers`、主备重试和共享 Registry，并保持 `VisionClient("opendesign")` 单参数兼容。
- cleanup（unregister/close）异常独立记录，不覆盖原始业务异常、不阻塞 permit 提交。
- 配置默认值可在无 `.env` 时安全 import；`minimum_calls > window_size` 会明确报错。
- 未修改 Java、`server.py`、`assistant_graph.py`、SSE 格式或图编排。

## 验证证据

| 命令 | 退出码 | 结论 |
|---|---:|---|
| `python -m py_compile config.py core/provider_resilience.py core/agent.py mimo_client.py tests/test_provider_resilience.py` | 0 | 语法通过 |
| `python -m pytest -q tests/test_provider_resilience.py` | 0 | `48 passed` |
| `python -m pytest -q tests/test_provider_resilience.py tests/test_model_slots.py tests/test_semantic_verifier.py tests/test_agent_hardening.py` | 0 | `81 passed` |
| `OPENDESIGN_API_KEY=ci-dummy MIMO_API_KEY=ci-dummy python -m pytest -q --ignore=tests/test_memory_store.py` | 0 | `1158 passed, 3 skipped, 6 subtests passed` |
| `git diff --check 281f292..3b519aa` | 0 | 无空白错误 |
| Java / `server.py` / `assistant_graph.py` 边界检查 | 0 | 无红线文件改动 |

- 定向测试覆盖：失败率/慢调用率、冷却半开、许可限量、旧调用污染、重复 permit、400/422/StreamCancelled、401/402/403、Retry-After、强制探针、流式 emitted、Vision 主备与 malformed/cleanup 异常。
- 全部测试均使用 Mock HTTP、假时钟或注入 sleep，不依赖真实供应商，也不消耗 MIMO/OpenDesign 额度。

## 审查结论

- 审查方式：只读验证子代理进行三轮审查。
- 第一轮发现：HALF_OPEN 许可无身份、旧 CLOSED 结果污染、Vision 原始异常被覆盖、配置校验缺失。
- 第二轮确认上述问题闭环，并发现 response `close()` 异常可绕过 permit 提交。
- 第三轮最终结论：**Ready to merge: Yes**，无 Critical/Important/Minor 阻塞问题。
- 关键修复：generation + ticket permit、所有异常路径 final release、cleanup 异常隔离、原始异常优先。

## 未完成或后续

- 分支已推送 GitHub；Run `46882311753` 的 `python-ci`、`java-ci` 均已通过。CI 证据：`.workflow/evidence/2026-12-02-provider-resilience-ci-run-46882311753.md`。
- MIMO 当前欠费，真实供应商 Failover 无法在本次执行线上 smoke；这不是代码阻塞项。额度恢复后可再执行一条受控请求确认实际链路。
- 熔断状态为进程内共享，不在多 worker/多副本间同步；这是本次契约边界，后续若需要跨进程一致性再单独立项。
- 默认参数（窗口 20、最小样本 5、慢调用 15s、冷却 30s）尚未用生产峰值流量调参。

## 停止条件检查

- [x] 验收标准全部有自动化与审查证据。
- [x] 指定定向及全量测试通过。
- [x] Java、SSE、图编排与 Java 线程池无改动。
- [x] 只读验证子代理返回 Ready。
- [x] 完成报告、项目状态和下一步已记录。
