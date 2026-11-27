# Rerank 实验云端只读评估（2026-11-27）

> 状态：evidence
> 结论：门槛未通过，不合并；保留为 Rag Lab 实验分支
> 性质：真实模型、真实 MySQL/Milvus 的只读实验，不是生产验证

## 1. 实验身份

| 项目 | 内容 |
|---|---|
| 分支 | `codex/rag-rerank-experiment` |
| commit | `26c0d5a830aeb248d5f3f8f3957c0cfb5cdc7ad3` |
| 云端隔离目录 | `/home/ubuntu/rag-rerank-eval-20261127` |
| 生产源码目录 | 未修改，仍为 `/home/ubuntu/ai-module` |
| Python 环境 | `/home/ubuntu/ai-module/venv` |
| pymilvus | `2.6.10` |
| 向量后端 | Milvus |
| MySQL/Milvus fallback | 进程内强制 `MILVUS_FALLBACK_TO_MYSQL=false` |
| rerank | `RERANK_ENABLED=true`，真实 HTTP 模型 |
| 模型 | `BAAI/bge-reranker-v2-m3` |
| 超时 | `RERANK_TIMEOUT_SECONDS=1.0` |

云端执行命令：

```bash
set -a
. /home/ubuntu/ai-module/.env
set +a
cd /home/ubuntu/rag-rerank-eval-20261127
RERANK_ENABLED=true \
MILVUS_FALLBACK_TO_MYSQL=false \
RERANK_TIMEOUT_SECONDS=1.0 \
/home/ubuntu/ai-module/venv/bin/python3 eval/eval_rerank.py
```

输出：

```text
ai-module/db/eval_rerank_output.json
SHA256 a4ce32a9e9131918abf0669dbd3cad1c924e205c93ab4e339c9c30050b6bc2ae
```

代码哈希（云端隔离目录文件 SHA256）：

| 文件 | SHA256 |
|---|---|
| `core/reranker.py` | `cf066c1e09fcdc18363a9cb84b6d789dd1e2031523412c911f9ca11c62b5652a` |
| `core/reranker_http.py` | `d93418d3b506b2a7824bdd17f204dc652381bd885b7daa9b68f2d15954e2913f` |
| `tools/hybrid_search.py` | `597619862d8f3a11c88c87b167c4e6b19b120ae5df82a1b4ad97462f13c01b96` |
| `eval/eval_rerank.py` | `17212ae3c8f948df201c6a7faac82c53cc6152c54db3dff89b504d5cf0810b3e` |

## 2. 数据规模

| 项目 | 数量 |
|---|---:|
| 案例 | 231 |
| 正样本查询 | 64 |
| 负样本查询 | 10 |
| 小类覆盖 | 32/32 |

每个查询执行三组：

- `baseline`：向量 3 + 关键词 3
- `expanded`：向量 10 + 关键词 10，不 rerank
- `rerank`：扩候选后调用真实 HTTP reranker，最终 5 条

## 3. 指标

| 模式 | Hit@5 | MRR | Top-1 | P@5 | Recall@5 | EmptyRate |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 1.0000 | 0.8750 | 50 | 0.6688 | 0.4991 | 1.00 |
| expanded | 0.9375 | 0.8690 | 50 | 0.6063 | 0.4452 | 1.00 |
| rerank | 0.9688 | 0.8448 | 48 | 0.6719 | 0.5049 | 1.00 |

延迟：

| 模式 | P50 | P95 | 检索 P95 | rerank-only P95 | 每查询路径增量 P95 |
|---|---:|---:|---:|---:|---:|
| baseline | 277.85ms | 390.21ms | 390.21ms | 0ms | 0ms |
| expanded | 279.69ms | 329.65ms | 329.65ms | 0ms | 61.93ms |
| rerank | 635.55ms | 845.45ms | 477.51ms | 456.22ms | 533.27ms |

rerank 调用统计：

- 正样本尝试：`64`
- 有效模型成功：`64`
- fallback：`0`
- `model_mode = http`
- `effective_model_mode = http`
- 没有使用 Noop 或 fallback 结果冒充模型结果

负样本：

- baseline / expanded / rerank 的 EmptyRate 均为 `1.00`，即 `10/10`

## 4. 门槛结果

**未通过。**

精确失败原因：

```text
Hit@5 fell below 1.000
MRR improvement below 0.025
fewer than 5 non-Top-1 queries moved to rank 1
rerank P95 overhead exceeds 300ms
```

对照门槛：

| 门槛 | 要求 | 实际 | 结果 |
|---|---:|---:|---|
| Hit@5 | `1.000` | `0.9688` | 失败 |
| MRR | ≥ baseline + 0.025 = `0.9000` | `0.8448` | 失败 |
| 非 Top-1 转 Top-1 | ≥ 5 | `4` | 失败 |
| rerank 路径增量 P95 | ≤ 300ms | `533.27ms` | 失败 |
| 负样本 EmptyRate | `1.00` | `1.00` | 通过 |

rerank Top-1 变化：

- 改善：`4` 条
- 回归：`6` 条
- baseline Top-1：`50`
- rerank Top-1：`48`

## 5. 失败样本

### 5.1 rerank 非 Top-1

| 小类 | 直白查询 | 口语查询 | 观测 |
|---|---|---|---|
| 交通与通行/交通设施损坏 | rank=2 | rank=2 | 前 5 命中，未到 Top-1 |
| 消防安全/消防通道占用 | rank=5 | rank=5 | 前 5 命中，明显后移 |
| 消防安全/消防设施故障 | rank=2 | rank=2 | 前 5 命中，未到 Top-1 |
| 建筑安全/危房 | MISS | MISS | 两条均未命中正确小类 |
| 建筑安全/高空坠物 | rank=2 | rank=2 | 前 5 命中，未到 Top-1 |
| 电气与燃气/私拉乱接 | rank=2 | rank=2 | 前 5 命中，未到 Top-1 |
| 施工安全/施工临时用电 | rank=2 | rank=2 | 前 5 命中，未到 Top-1 |
| 环境与其他/其他 | rank=3 | rank=3 | 前 5 命中，未到 Top-1 |

rerank 共 `16/64` 条非 Top-1，其中 `2/64` 为 MISS。

### 5.2 expanded 失败

expanded 共 `14/64` 条非 Top-1：

- 交通设施损坏：rank=7，A/B 均未进 Hit@5
- 危房：rank=6，A/B 均未进 Hit@5
- 其余 10 条仍在前 5，但未到 Top-1

expanded 的 Hit@5 从 baseline 的 `1.0000` 降至 `0.9375`。

### 5.3 baseline 非 Top-1

baseline 仍有原有 `14/64` 条非 Top-1，主要集中在：

- 交通设施损坏 rank=4
- 消防设施故障 rank=2
- 危房 rank=4
- 裸露/老化电线 rank=2
- 燃气泄漏 rank=2
- 施工临时用电 rank=2
- 其他 rank=2

## 6. 运行完整性

- 真实 HTTP reranker 冒烟测试成功返回分数
- 完整评测中 64/64 正样本 rerank 调用成功
- `rerank_fallbacks=0`
- 没有 Milvus fallback 日志
- 没有 traceback、检索异常或超时导致的替代结果
- 脚本退出码为 `1`，原因是预注册门槛未通过，不是运行崩溃
- 单次运行，无重复采样方差数据

## 7. 决策

- **merge_eligible = false**
- 不合并到主项目
- 保留 `codex/rag-rerank-experiment` 分支作为 Rag Lab 材料
- 后续如继续实验，需要新的计划和新一轮只读评估；不得把本次结果写成生产收益
