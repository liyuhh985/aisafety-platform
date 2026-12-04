# 2026-12-04 本周完整模拟面试记录

## 总分

- 综合得分：**84/100**
- 结论：**部分掌握**

## 分段得分

| 模块 | 分数 | 结论 |
|---|---:|---|
| 自我介绍 | 82 | 身份、方向、项目、可靠性链路完整；AI 工作流细节与口语精简需补 |
| 项目连续追问 | 78 | Outbox/幂等链路基本清楚；回执丢失分类、Relay 扫描状态和最终正确性底线有混淆 |
| Java/Spring/MySQL/Redis/MQ | 82 | Spring 代理、事务、MQ 确认机制较稳；缓存失败补偿错误 |
| AI/RAG/Agent | 82 | 检索链路、指标、rerank 取舍较好；BM25 边界和 interrupt 时序需纠正 |
| 算法 LeetCode 56 | 95 | 排序、合并、边界和复杂度均正确 |

## 已掌握

- 自我介绍主线与项目技术含量表达。
- Spring 自调用绕过代理、`REQUIRES_NEW` 和锁包住独立事务。
- 唯一索引、RR ReadView、独立事务回查的基本机制。
- `publisher confirm` 与 `consumer ACK` 的职责区别。
- RAG 向量/关键词互补、Hit@K/Recall@K/MRR、线上无 gold 的评估边界。
- LeetCode 56 合并区间。

## 核心弱项

1. **数据库已提交后不能因缓存删除失败而回滚 MySQL**：正确做法是提交后失效本地缓存并重试/补偿 Redis 删除，接受短时最终一致。
2. **最终正确性底线是数据库唯一索引/CAS，不是 Reconciler**：Reconciler 负责修复不确定状态；锁只降低并发碰撞。
3. **事实边界**：BM25 优化与 chunking/Parent-Child 属于独立 Lab；主项目有关键词召回，不等于相关优化已合入。`interrupt` 必须严格位于建单等副作用之前。
4. **回执丢失分类**：发布失败会抛异常重试；Broker 已接收但消费丢失，由持久队列和 Reconciler 收敛。

## 事实夸大检查

- 没有声称部署 vLLM 或量化实践。
- 没有声称 rerank 已上线。
- 但曾把 BM25 说成主项目已上线，需按上述边界纠正。
- 锁/事务修复只能说独立分支 `2f9bfb4` Ready，不能说已合入 main。

## 下一周起点

- 2026-12-05 先复测缓存补偿、最终正确性底线、BM25/Lab 与 interrupt 时序。
- 2026-12-07 主线进入 JUC、线程池、锁、JMM、JVM、GC。
- 技术进阶可进入 `2B`（Prompt Injection 多层防御 + RAG 忠实度 Faithfulness Lab）。