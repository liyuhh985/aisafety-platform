# Vision V2 标注复核摘要

> 状态：evidence
> 最后核对：2026-11-07
> 来源：`review_decisions.jsonl`
> 说明：本文记录 v2.0 人工复核候选池，不是最终 v2.1 model_consensus 结果；最终诊断集见 `REPORT.model_consensus.md`。

## 总体结果

| 项目 | 数量 |
|---|---:|
| 总候选 | 200 |
| 可用 reviewed | 124 |
| 排除 excluded | 76 |
| 正样本 | 25 |
| 负样本 | 99 |

## 分 split

| split | reviewed | excluded |
|---|---:|---:|
| dev | 87 | 53 |
| test | 37 | 23 |

## 标注来源

| 来源 | 数量 | 说明 |
|---|---:|---|
| ai_direct | 118 | 本轮 AI 直接标注，未逐张人工确认 |
| human_confirmed_ai_prelabel | 32 | AI 初标后由用户确认 |
| legacy_review | 50 | 早期人工记录，原数据未写 label_source |

按当前协议，`ai_direct` 标签只能作为复核辅助。冻结正式 benchmark 前仍需人工抽检或逐张确认。


## 正样本大类分布

| 大类 | 数量 |
|---|---:|
| building | 3 |
| construction | 5 |
| elevator_special | 1 |
| environment_other | 2 |
| fire | 2 |
| municipal | 9 |
| traffic | 2 |
| utility | 1 |

## 结论

当前候选池**不能冻结为原计划的 100 正 / 100 负 benchmark**。

- 原始 100 个正样本候选中只有 22 个最终确认为正样本；
- 另有 3 个负样本候选被复核为真实隐患；
- test split 只有 8 个正样本，达不到 30 个正样本的冻结门槛；
- 需要补充正样本候选并重新抽样，或把目标改为更小的不平衡诊断集。

在补齐正样本并与用户确认最终口径前，不应运行 `freeze_test.py`，也不应把该结果写成已完成 benchmark。
