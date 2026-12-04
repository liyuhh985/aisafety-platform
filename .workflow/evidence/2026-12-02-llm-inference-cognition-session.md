# 学习会话记录

- 日期：2026-12-02
- 主题：验收 `codex/provider-resilience` 落地成果 & P2 模型推理核心认知（Prefill/Decode、KV Cache、TTFT/TPOT、PagedAttention）
- 本次类型：新内容（外加前置工程验收）

## 本次目标

1. 通过只读验证子代理核查 `codex/provider-resilience` 代码改动边界、本地测试与 CI Run `#46882815036`。
2. 掌握 LLM 推理两阶段（Prefill 计算受限 vs Decode 显存带宽受限）及 TTFT/TPOT 的硬件成因。
3. 掌握 KV Cache 空间换时间代价、Prefix Caching 摆放规则、Continuous Batching、PagedAttention 与量化的工程直觉，并关联项目实际设计（严守不伪造部署经验红线）。

## 学习与练习

- 核心讲解：
  - Prefill 并行前向与 Decode 自回归串行搬运权重对比；Batching 在 Decode 阶段分摊权重搬运成本的原理。
  - 输入 Token 与输出 Token 的计费及硬件耗时差异；KV Cache 消除平方重算的同时受制于单会话显存容量；Prefix Caching 对固定前置规则的要求。
  - Continuous Batching（Iteration-level 调度）、PagedAttention（Block Table 页表 + 非连续物理块 + CoW 共享前缀）以及 INT8/FP8 量化对权重搬运体积与 TPOT 的直接改善。
- 示例：对照主项目 `ai-module/core/agent.py` 流式 TTFT 慢调用判定、Skill 按大类按需加载与 20 条历史截断。
- 主动回忆或练习：完成“输入 vs 输出 Token”自主推演与 Step 1～3 共 6 道跨场景分析判断（甲/乙请求耗时瓶颈、32 并发 Decode Batch、Prefix Caching 防穿透顺序、PagedAttention、INT8 量化加速阶段判断）。

## 掌握证据

- 验证方式：只读验证子代理代码及 CI 实测验收 + Step 1～3 连续情境推导测验。
- 结果：
  - `codex/provider-resilience` 验证通过：`48 passed in 0.71s`，Python 离线套件 `1158 passed, 3 skipped, 6 subtests passed`，云端 CI Run `#46882815036` 双作业全绿，无红线越界。
  - `P2 模型推理认知` 综合 **86 分（已掌握）**：Prefill/Decode、Decode Batching、KV Cache、Prefix Caching 与量化瓶颈全部推导准确，PagedAttention 抓准连续预留内部/外部碎片 pain point（仅补充明确对应 Block Table 与 CoW）。
- 仍需补强：补全 PagedAttention 中 `Block Table`（页表）与 `CoW`（多会话写时复制共享前缀）术语表达；周五模拟做 90 秒脱稿串联。

## 状态更新

- 当前状态：已掌握
- 已掌握的要点：见 `E:\MyProjects\personal-workflow\state\learning-progress.md` 对应条目。
- 未掌握的要点：PagedAttention 与 OS 页表/CoW 类比表述待脱稿熟练；绝对不伪造 vLLM 部署实践。

## 下次起点

- 下一次学习内容：
  - 每日主线轨（2026-12-03）：先三题复测清理任务状态、claim_version 领取时机、限流入口，随后进入 `RAG、BM25 Lab、Agent 与证据校验`。
  - 技术进阶轨可选下一步：清理 `codex/provider-resilience` 文档笔误并评估合入；或立契约修复 `HazardServiceImpl.createAi` 同事务 RR 回查漏洞；或在 2026-12-04 周五模拟中收口 `TraceId` / `Provider Resilience` / `模型推理` 脱稿口述。
- 下一次复习日期：2026-12-06
