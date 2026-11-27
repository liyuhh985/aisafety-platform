# Rerank 实验云端只读评估（2026-11-27）

> 状态：evidence
> 结论：当前预注册门槛未通过，不合并；保留为 Rag Lab 实验分支
> 性质：真实模型、真实 MySQL/Milvus、oracle 大类过滤的只读实验，不是生产验证

## 1. 实验身份

| 项目 | 内容 |
|---|---|
| 分支 | `codex/rag-rerank-experiment` |
| 代码 commit | `8ddd5f5` |
| 云端隔离目录 | `/home/ubuntu/rag-rerank-eval-20261127-v2` |
| 生产源码目录 | 未修改，仍为 `/home/ubuntu/ai-module` |
| Python 环境 | `/home/ubuntu/ai-module/venv` |
| pymilvus | `2.6.10` |
| 向量后端 | Milvus |
| MySQL/Milvus fallback | 进程内强制 `MILVUS_FALLBACK_TO_MYSQL=false` |
| rerank | `RERANK_ENABLED=true`，真实 HTTP 模型 |
| 模型 | `BAAI/bge-reranker-v2-m3` |
| 超时 | `RERANK_TIMEOUT_SECONDS=1.0` |

本次口径已替换此前“10+10 候选 + 向量优先截断”的混淆实验：

- baseline：生产现状 `vector_k=3, keyword_k=3`
- candidates：`vector_k=5, keyword_k=5`
- 候选先按 oracle 大类过滤，再按 id 去重
- 不执行“向量在前、关键词补尾”的 rerank 前截断
- candidates 和 rerank 使用完全相同的候选池
- rerank 最终输出 5 条

重要限制：

```text
major filter 使用 QUERY_SET 中的 gold major，属于 oracle-major 实验。
不能把本报告写成线上大类预测准确率或完整生产链路效果。
```

云端执行命令：

```bash
set -a
. /home/ubuntu/ai-module/.env
set +a
cd /home/ubuntu/rag-rerank-eval-20261127-v2
RERANK_ENABLED=true \
RERANK_CANDIDATE_K=5 \
MILVUS_FALLBACK_TO_MYSQL=false \
RERANK_TIMEOUT_SECONDS=1.0 \
/home/ubuntu/ai-module/venv/bin/python3 eval/eval_rerank.py
```

输出：

```text
ai-module/db/eval_rerank_output.json
SHA256 51c461ef086ac10e4602c740c24ac1230cb6bf7b32192354475a576c0e686036
```

代码哈希（云端隔离目录文件 SHA256）：

| 文件 | SHA256 |
|---|---|
| `core/reranker.py` | `cf066c1e09fcdc18363a9cb84b6d789dd1e2031523412c911f9ca11c62b5652a` |
| `core/reranker_http.py` | `d93418d3b506b2a7824bdd17f204dc652381bd885b7daa9b68f2d15954e2913f` |
| `tools/hybrid_search.py` | `1cdaa824a634d32049aa416577206b2af6f4a11a33f90fc3fe03b11757099a4a` |
| `eval/eval_rerank.py` | `9daa792ad0220edddc3a128113651d69a6274d6443e624d6f9aea75cbd8e0220` |

## 2. 数据规模

| 项目 | 数量 |
|---|---:|
| 案例 | 231 |
| 正样本查询 | 64 |
| 负样本查询 | 10 |
| 小类覆盖 | 32/32 |

候选统计：

- 平均过滤后候选数：`6.08`
- gold 在候选池中的查询：`64/64`
- rerank 正样本调用：`64/64` 成功
- rerank fallback：`0`
- `model_mode=http`
- `effective_model_mode=http`

## 3. 指标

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
- rerank Hit@5、EmptyRate：保持通过

rerank 相对同候选池 candidates：

- MRR：`0.9375 → 0.9594`
- Top-1：`56 → 60`
- P@5：`0.8313 → 0.8000`
- Recall@5：`0.6176 → 0.5931`

观测：rerank 进一步提升了 Top-1/MRR，但也让 Top-5 的集合精度和集合召回低于未 rerank 的候选池。

## 4. 延迟

| 模式 | P50 | P95 | 检索 P95 | rerank-only P95 | 相对 baseline 路径增量 P95 |
|---|---:|---:|---:|---:|---:|
| baseline | 279.88ms | 409.33ms | 409.33ms | 0ms | 0ms |
| candidates | 296.64ms | 416.90ms | 416.90ms | 0ms | 116.27ms |
| rerank | 544.43ms | 687.79ms | 416.90ms | **291.44ms** | **385.48ms** |

当前 `gate_result()` 使用“相对 baseline 的每查询路径增量 P95”，因此按现有预注册实现判定为：

```text
rerank P95 overhead exceeds 300ms
```

补充观测：

- rerank 模型自身 P95 为 `291.44ms`，低于 300ms
- 5+5 候选检索相对 baseline 的路径增量 P95 为 `116.27ms`
- 端到端路径增量 P95 为 `385.48ms`
- 不能事后把门槛改写成模型-only 来制造通过；是否调整门槛属于新的实验决策

## 5. 门槛结果

**当前预注册实现：未通过。**

精确失败原因：

```text
rerank P95 overhead exceeds 300ms
```

其他质量门槛均通过：

| 门槛 | 结果 |
|---|---|
| Hit@5 = 1.000 | 通过，`1.0000` |
| MRR 至少 +0.025 | 通过，`+0.0844` |
| 至少 5 条非 Top-1 进入 Top-1 | 通过，`10` |
| rerank 真实调用成功 | 通过，`64/64` |
| 负样本 EmptyRate=1.00 | 通过 |
| 路径增量 P95 ≤300ms | 未通过，`385.48ms` |

## 6. 失败样本

### baseline：14/64 非 Top-1

- 交通设施损坏 rank=4
- 消防设施故障 rank=2
- 危房 rank=4
- 裸露/老化电线 rank=2
- 燃气泄漏 rank=2
- 施工临时用电 rank=2
- 其他 rank=2

### candidates：8/64 非 Top-1

- 消防设施故障 rank=2
- 危房 rank=2
- 燃气泄漏 rank=2
- 施工临时用电 rank=2

均在前 5 命中，gold 全部在过滤后的候选池中。

### rerank：4/64 非 Top-1

- 危房 explicit rank=5
- 危房 colloquial rank=5
- 施工临时用电 explicit rank=2
- 施工临时用电 colloquial rank=2

危房场景中 gold 在候选池内，但 reranker 仍把 `墙体开裂/倾斜` 案例排在前面。其余改善：

- `交通设施损坏`、`消防设施故障`、`裸露/老化电线`、`燃气泄漏`、`其他`均进入 Top-1

## 7. 运行完整性

- 真实 HTTP reranker 冒烟成功
- 完整评测 64/64 正样本调用成功
- `rerank_fallbacks=0`
- 无 Milvus fallback 日志
- 无 traceback、检索异常或超时替代
- 脚本退出码 `1` 是预注册门槛失败，不是脚本崩溃
- 单次运行，无重复采样方差数据
- 本次为 oracle-major 过滤，不是线上大类预测闭环

## 8. 决策

- **merge_eligible = false**
- 按现有门槛不合并主项目
- 保留 `codex/rag-rerank-experiment` 分支作为 Rag Lab 材料
- 本次已证明：修正候选口径后，5+5 大类过滤与 id 去重本身带来明显 MRR/Top-1 提升，rerank 在同一候选池上继续提升 MRR/Top-1
- 当前阻塞点已从“效果没有提升”变成“端到端路径延迟超门槛”
- 后续若继续，应作为新实验单独决定：
  - 延迟门槛到底衡量 model-only 还是完整部署路径
  - 是否需要进一步降低 5+5 候选检索或 rerank 端到端延迟
  - 预测大类过滤与 oracle-major 过滤的敏感性
