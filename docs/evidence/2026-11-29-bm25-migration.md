# BM25 Keyword Retrieval Migration Evidence

> 状态：current
> 日期：2026-11-29
> 范围：案例、法规、知识库关键词检索从 MySQL LIKE 切换到进程内 BM25

## 1. 实现

- 中文分词：`jieba 0.42.1`
- BM25：`rank_bm25 0.2.2` 的 `BM25Plus`
- 索引：每表进程内快照，默认 60 秒 TTL
- 刷新：`invalidate_bm25_index(table=None)`
- 预热：AI 服务启动后后台构建三张表索引
- 失败策略：BM25 失败时混合检索降级为仅向量结果，不回退旧 LIKE
- 查询门禁：
  - 多 token 查询要求最低覆盖；
  - 类别路径精确命中可单独锚定；
  - 负样本文本不会被单个通用词误召回

## 2. 检索评测

基线：`docs/evidence/2026-11-27-eval-retrieval-v2c.txt`
新结果：`docs/evidence/2026-11-29-bm25-retrieval-eval.txt`

| 指标 | 原 LIKE/词元计数 | BM25 | 结论 |
|---|---:|---:|---|
| 槽位空 Hit@5 | 1.000 | 1.000 | 持平 |
| 槽位空 MRR | 0.917 | **0.932** | 提升 |
| 槽位空 P@5 | 0.739 | 0.700 | 下降，但 P@ret 0.823→0.828 |
| 槽位有值 Hit@5 | 1.000 | 1.000 | 持平 |
| 槽位有值 MRR | 0.896 | **0.912** | 提升 |
| 槽位有值 P@5 | 0.691 | 0.661 | 下降，但 P@ret 0.786→0.814 |
| 负样本 EmptyRate | 1.00 | **1.00** | 持平 |

说明：

- P@5 下降与严格覆盖率门禁后平均返回条数从 4.4 降到 4.1 有关；
- 返回结果纯度 P@ret 同时上升；
- Hit@5、MRR、负样本拦截均达到或优于基线。

## 3. 延迟

- 首次进程初始化：约 1.0–1.7 秒，主要是 jieba 字典加载；
- BM25 热查询：约 0.4–0.7 ms；
- 负样本查询（索引已热）：约 1.5 ms；
- 服务启动后已后台预热，不把初始化成本放到首个用户请求。

## 4. 自动化

- Python：`1141 passed, 3 skipped, 6 subtests passed`
- BM25 / 检索定向测试：全部通过

## 5. 线上部署

- 运行时依赖已安装：`jieba==0.42.1`, `rank-bm25==0.2.2`
- AI 服务重启后 `/api/ai/health`：200
- 案例检索和法规检索均返回真实结果
- 负样本“今天上海天气怎么样”返回空结果

关键备份：

- `tools/hybrid_search.py.bak-20261129T114500`
- `config.py.bak-20261129T114500`
- `server.py.bak-20261129T114500`
- `requirements.txt.bak-20261129T114500`

## 6. 部署哈希

```text
bm25_search.py    eb0220225104489a63204797ef1c9b96babab29a9d7557010f60df22f8229154
hybrid_search.py  1a37a14a7e99980ea2fe86ab522fb857f0e34aa26100e32dc61c64f437ac8014
config.py         e98f8d053da8a8de9228951b13fa46238f3cf0fa5b61fdeaaa20962854fcc1b9
server.py         d0ea18d91e3ca06685d8daf8c26d790fde5235618aa94f9fc6fc1c9e742901f1
```

本地与线上哈希一致。

## 7. 后续边界

当前实现适合几千文档以内的单实例。若未来案例/法规达到十万级或需要多实例共享索引，应迁移到独立搜索服务；当前 233/145/30 的规模不需要 Elasticsearch/OpenSearch。

