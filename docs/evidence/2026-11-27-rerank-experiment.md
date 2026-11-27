# Rerank 实验云端只读评估（2026-11-27）

> 状态：evidence
> 结论：新验收口径下仍因 rerank 模型 P95 超过 300ms 未通过，不合并
> 性质：真实模型、真实 MySQL/Milvus、oracle 大类过滤的只读实验，不是生产验证

## 1. 最终实验口径

| 项目 | 内容 |
|---|---|
| 分支 | `codex/rag-rerank-experiment` |
| 代码 commit | `f6da986` |
| 云端隔离目录 | `/home/ubuntu/rag-rerank-eval-20261127-v3` |
| 生产源码目录 | 未修改，仍为 `/home/ubuntu/ai-module` |
| Python 环境 | `/home/ubuntu/ai-module/venv` |
| pymilvus | `2.6.10` |
| 向量后端 | Milvus |
| MySQL/Milvus fallback | 强制 `MILVUS_FALLBACK_TO_MYSQL=false` |
| rerank | `RERANK_ENABLED=true`，真实 HTTP 模型 |
| 模型 | `BAAI/bge-reranker-v2-m3` |
| 超时 | `RERANK_TIMEOUT_SECONDS=1.0` |

候选链路：

- baseline：生产现状 `vector_k=3, keyword_k=3`
- candidates：`vector_k=5, keyword_k=5`
- 过滤：按 oracle gold major 过滤
- 去重：规范化 id 后去重
- 排序：候选池不做“向量优先、关键词补尾”式截断
- candidates 和 rerank 使用完全相同的候选池
- rerank 最终输出 5 条

重要限制：

```text
major filter 使用 QUERY_SET 中的 gold major，属于 oracle-major 实验。
不能把本报告写成线上大类预测准确率或完整生产链路效果。
```

新验收口径（产品侧确认端到端增量预算 500ms）：

```text
Hit@5 = 1.000
MRR >= baseline + 0.025
至少 5 条非 Top-1 查询进入 Top-1
rerank 模型自身 P95 <= 300ms
端到端路径增量 P95 <= 500ms
负样本 EmptyRate = 1.00
```

输出：

```text
ai-module/db/eval_rerank_output.json
SHA256 14927e4170d78c29d28412658b64613fcd810d0a2fbc9f540df4263ee4f46a5f
```

代码哈希（云端隔离目录 SHA256）：

| 文件 | SHA256 |
|---|---|
| `core/reranker.py` | `cf066c1e09fcdc18363a9cb84b6d789dd1e2031523412c911f9ca11c62b5652a` |
| `core/reranker_http.py` | `d93418d3b506b2a7824bdd17f204dc652381bd885b7daa9b68f2d15954e2913f` |
| `tools/hybrid_search.py` | `1cdaa824a634d32049aa416577206b2af6f4a11a33f90fc3fe03b11757099a4a` |
| `eval/eval_rerank.py` | `1f33e7c036bbc2685551996453b4e4f12e7c15c27d83f1ab1c76405be42d7888` |

## 2. 数据规模与完整性

| 项目 | 数值 |
|---|---:|
| 案例 | 231 |
| 正样本查询 | 64 |
| 负样本查询 | 10 |
| 平均过滤后候选数 | 6.08 |
| gold 在过滤后候选池中 | 64/64 |
| rerank 成功调用 | 64/64 |
| rerank fallback | 0 |
| model mode | `http` |
| effective model mode | `http` |

无 Milvus fallback 日志、无 traceback、无检索异常。脚本退出码 `1` 是门槛失败，不是运行崩溃。

## 3. 效果指标

| 模式 | Hit@5 | MRR | Top-1 | P@5 | Recall@5 | EmptyRate |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 1.0000 | 0.8750 | 50 | 0.6688 | 0.4991 | 1.00 |
| candidates | 1.0000 | 0.9375 | 56 | 0.8313 | 0.6176 | 1.00 |
| rerank | 1.0000 | **0.9594** | **60** | 0.8000 | 0.5931 | 1.00 |

相对 baseline：

- candidates MRR：`+0.0625`
- rerank MRR：`+0.0844`
- candidates Top-1：`50 → 56`
- rerank Top-1：`50 → 60`
- rerank Top-1 改善：`10`
- rerank Top-1 回归：`0`
- Hit@5 和 EmptyRate 保持通过

rerank 相对同候选池 candidates：

- MRR：`0.9375 → 0.9594`
- Top-1：`56 → 60`
- P@5：`0.8313 → 0.8000`
- Recall@5：`0.6176 → 0.5931`

观测：rerank 进一步改善 Top-1/MRR，但 Top-5 的集合精度与集合召回低于未 rerank 的候选池。

## 4. 延迟

| 模式 | P50 | P95 | 检索 P95 | rerank-only P50 | rerank-only P95 | 路径增量 P95 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 263.46ms | 411.07ms | 411.07ms | 0ms | 0ms | 0ms |
| candidates | 264.69ms | 439.95ms | 439.95ms | 0ms | 0ms | 176.49ms |
| rerank | 520.03ms | 732.78ms | 439.95ms | 253.19ms | **313.25ms** | **459.62ms** |

门槛判断：

- rerank 模型自身 P95：`313.25ms`，超过 300ms，失败
- 端到端路径增量 P95：`459.62ms`，低于 500ms，通过
- 精确失败原因：`rerank P95 overhead exceeds 300ms`

## 5. 延迟稳定性

本次修正口径前后各跑了一次真实评测，排序指标完全一致：

| 运行 | rerank-only P95 | 路径增量 P95 | 结果 |
|---|---:|---:|---|
| v2 | 291.44ms | 385.48ms | model-only 通过，旧 300ms 路径门槛失败 |
| v3 | 313.25ms | 459.62ms | model-only 失败，新 500ms 路径门槛通过 |

两次运行说明：

- 外部 HTTP reranker P95 有约 20ms 以上波动
- 路径增量 P95 有约 74ms 波动
- 单次 P95 接近门槛时，不能把一次结果当作稳定 SLA
- 当前质量提升稳定，延迟稳定性不足

## 6. 门槛结果

**未通过。**

```text
rerank P95 overhead exceeds 300ms
```

通过项：

- Hit@5 `1.0000`
- MRR `+0.0844`
- Top-1 改善 `10`
- 真实调用成功 `64/64`
- EmptyRate `1.00`
- 端到端路径增量 P95 `459.62ms <= 500ms`

## 7. 失败样本

rerank 仅 4/64 非 Top-1：

- 危房 explicit rank=5
- 危房 colloquial rank=5
- 施工临时用电 explicit rank=2
- 施工临时用电 colloquial rank=2

两条危房查询的 gold 都在候选池内，reranker 仍把 `墙体开裂/倾斜` 案例排在前面。其余原异常类别均进入 Top-1：

- 交通设施损坏
- 消防设施故障
- 裸露/老化电线
- 燃气泄漏
- 其他

## 8. 决策

- **merge_eligible = false**
- 不合并主项目
- 保留分支作为 Rag Lab 材料
- 不应为了通过而再次事后修改门槛
- 当前阻塞点明确为外部 reranker 的 P95 稳定性，不是排序质量
- oracle-major 过滤仍属于实验条件，不是线上大类预测性能

## 9. 后续延迟优化方向

以下均为后续可验证方向，不是本次已实现结论：

1. HTTP 连接复用：当前每次 `requests.post` 都可能重新建连，可改为持久 `Session`/连接池。
2. 降低文档 token 数：对 title/description 设置更短的长度上限。
3. 选择性 rerank：只对 Top-1 分数接近、候选边界模糊的查询调用模型，避免 64 条全部调用。
4. 本地或同机部署 reranker，去掉公网 API 往返。
5. 使用更小/更快的模型、量化模型或 ONNX Runtime。
6. 并行化向量与关键词召回，复用 embedding/检索连接。
7. 缓存重复 query+candidate-set 的 rerank 结果。
8. 对多隐患请求按类别并行 rerank，并做限流与连接池压测。
