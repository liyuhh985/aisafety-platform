# 学习会话记录

- 日期：2026-12-02
- 主题：P2 模型推理认知：Prefill / Decode 与 TTFT / TPOT
- 本次类型：新内容（独立技术进阶轨）

## 本次目标

1. 用直观类比理解 Prefill 为什么是计算密集型，以及它如何决定 TTFT。
2. 理解 Decode 为什么在单序列、小 Batch 下是显存带宽密集型，以及它如何决定 TPOT。
3. 能把 Prompt 长度、输出长度、Batch 与 SSE 首字/逐字体验关联起来，且不声称项目做过 vLLM/KV Cache 优化。

## 学习与练习

- 核心讲解：Prefill 一次性并行处理全部已知输入 Token，形成首 Token 并写入逐层 KV Cache；Decode 每步只新增一个 Token，但必须流式读取模型权重和历史 KV。
- 示例：70B 模型 BF16 权重约 140GB；Batch=1 时每个输出 Token 都需要近似搬移全量权重，算术强度低，因此 GPU 算力单元常等待 HBM 数据。
- 主动回忆或练习：待用户回答“长 Prompt 主要拉高 TTFT 还是 TPOT”以及“为什么增加 Batch 能改善 Decode 吞吐”。

## 掌握证据

- 验证方式：等待用户用自己的话复述或完成上述两个判断。
- 结果：本轮尚未收集到独立掌握证据，状态不升级。
- 仍需补强：Prefill 与 Decode 的瓶颈差异；Batch 对权重读取的摊销；TTFT/TPOT 与端到端延迟公式。

## 状态更新

- 当前状态：学习中
- 已掌握的要点：尚未判定；仅完成讲解。
- 未掌握的要点：Prefill/Decode 的瓶颈归因；Batch 对 Decode 吞吐的影响。

## 下次起点

- 下一次学习内容：完成主动回忆后进入 KV Cache 容量、Continuous Batching 与 PagedAttention。
- 下一次复习日期：2026-12-03
## 主动回忆结果（2026-12-02）

- 复述得分：85/100（仅限输入/输出 Token 自回归链与 KV Cache 子点）。
- 答对：输入是请求时给定上下文，输出是模型逐步预测的新 Token；首 Token 基于全部输入，后续 Token 基于输入加已生成 Token；大量输入先经过 Prefill，因此主要拉高 TTFT；KV Cache 用于避免 Decode 时重复计算过去 Token。
- 需纠正：KV Cache 缓存的是 Transformer 逐层 Key/Value 张量，不是原始 Token 文本或完整隐藏状态；已生成 Token 在下一次 Decode 步才被写入 Cache。
- 仍未验收：接口侧输入/输出 Token 区别、Batch 对 Decode 权重读取的摊销、Continuous Batching 与 PagedAttention。
- 状态结论：子点通过，P2 主题整体仍为部分掌握。

## 追加 Batch Decode 场景（2026-12-02）

- 场景：同一模型并行 Decode 32 条序列，把每序列 1 个新 Token 组成 [32 × d] 批次。
- 讲解结论：模型权重按层对被 Batch 内所有行复用，每层权重大约只搬运一次，不是 32 次；被放大的是计算量和 KV Cache 读取量。Batch 提高算术强度、GPU 利用率和系统吞吐，但单用户 TPOT 不会缩短 32 倍，可能持平或因计算/KV/调度而略微变差。
- 掌握证据：仍待用户复述“权重一次复用、吞吐上升、TPOT 不按 1/32 下降”后再升级。

## Batch 子点主动回忆结果（2026-12-02）

- 复述得分：90/100。
- 答对：`[32 × d]` 表示一个 Decode Step 内同时推进 32 条活跃序列；`[1 × d]` 是 Batch=1；每个 Decode Step 对每条序列只产出一个 Token，因此 Batch=32 时该步总共产出 32 个 Token。
- 需精确化：这里“同时服务 32 个会话”是一个 Decode Step 内各推进一个 Token，不是 32 个会话一次生成完毕；同一会话内部仍按 Token 串行推进。
- 状态结论：Batch Decode 矩阵子点已掌握；P2 整包仍待 Continuous Batching / PagedAttention。

## 推理引擎三大优化讲解（2026-12-02）

- Continuous Batching：把调度粒度从整请求降为 Decode Iteration；已完成序列在迭代边界移除并释放 KV，新序列可在后续迭代加入。提升 GPU 利用率与系统吞吐，降低新请求排队 TTFT，但不保证单用户 TPOT 不变。
- PagedAttention：用固定大小物理 KV Page + Block Table 做逻辑到物理映射，按需分配；支持共享前缀页引用和 Copy-on-Write。主要改善 KV 显存碎片与并发容量，不是直接提升单请求计算速度。
- 量化：BF16/FP16 → FP8/INT8/INT4 降低权重体积与 HBM 读量，主要缓解 Decode 带宽瓶颈和显存容量；因 dequant、KV/Attention 仍占带宽及精度损失，不能声称必然 2 倍加速。
- 项目边界：当前主链路仍是云端 API；Provider Resilience 实现在独立分支 `codex/provider-resilience`，流式路径用 TTFT 记录慢调用，非流式路径记录总时延；不能表述为主项目已自建 vLLM/KV Cache 优化。
- 掌握证据：仍待用户完成三个场景复述。
