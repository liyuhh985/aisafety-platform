# BM25 Keyword Retrieval Design

> 状态：implemented-and-deployed
> 日期：2026-11-28
> 范围：替换案例、法规、知识库的 MySQL `LIKE ... LIMIT 500` 关键词分支

## 1. 目标

把当前关键词检索从：

```text
LIKE 宽召回
-> LIMIT 500
-> Python 统计命中 token 数
-> 标题字段加分
-> id 兜底
```

替换为真正的 BM25 排序，同时保持现有混合检索输出契约不变。

## 2. 选择方案

采用进程内 BM25：

- 中文分词：`jieba`
- BM25：`rank_bm25.BM25Plus`（小语料下比 Okapi 更稳定，避免单文档/高覆盖词产生零或负 IDF）
- 数据源：仍为 MySQL，不增加独立搜索服务
- 索引：按表懒加载，进程内缓存
- 刷新：默认 60 秒 TTL，并暴露显式 `invalidate(table)`
- 检索规模：适合当前 233 案例 / 145 法规 / 30 知识，后续扩容到数千文档仍可用

不选择 MySQL FULLTEXT，因为 MySQL 的 relevance 不是严格 BM25。
不选择 Elasticsearch/OpenSearch，因为当前单实例和小语料下运维成本没有必要。

## 3. 字段加权

文档字段以重复 token 的方式表达权重：

| 表 | 字段权重 |
|---|---|
| `tb_hazard_case` | `category x3`, `title x2`, `description x1` |
| `tb_regulation` | `category x2`, `law_name x2`, `keywords x3`, `content x1` |
| `tb_hazard_knowledge` | `category x2`, `title x2`, `content x1` |

DB 中仍保存原始字段，字段权重只在构建 BM25 文档时使用。

## 4. 查询分词

- `jieba.lcut_for_search`
- 转小写
- 去空白和纯标点
- 去内置中文停用词
- 保留长度至少 2 的字词或字母数字 token

查询 token 保留重复次数，BM25 可感知查询词频。

- 查询覆盖率门槛：3 个以上查询 token 时至少命中 2 个，且随 token 数按 `BM25_MIN_MATCH_RATIO` 提高。
- 类别精确锚点：查询 token 与类别路径分段完全一致时允许单 token 命中，并增加类别加权，解决“其他”等泛标签漏召回。

## 5. 结果契约

`keyword_search` 继续返回现有 dict 结构：

- 案例：原始案例字段 + `table`
- 法规：`id/title/description/category/keywords`
- 知识：原始知识字段
- 额外写入 `match_score = BM25 score`

调用方不需要感知索引实现。

## 6. 缓存与刷新

- 每个表一份索引快照。
- 首次查询加载该表全部文档并构建 BM25。
- TTL 内复用。
- TTL 过期后重建。
- 提供 `invalidate(table=None)`，供后续写入链路显式刷新。
- 使用锁保证并发首次构建只发生一次。
- 服务启动后后台预热三张表，避免首个用户请求承担 jieba 初始化成本。

## 7. 失败降级

- BM25 构建或查询失败时记录 warning。
- `hybrid_search` 降级为仅向量结果，不阻断报告链路。
- 不在失败时回退到旧 `LIKE` 实现，避免两套关键词语义长期并存。

## 8. 验收

1. 关键词路径不再执行 `LIKE`。
2. BM25 排序可解释、可测试。
3. 输出契约不变。
4. 现有 66 条检索评测上：
   - `Hit@5` 不低于原实现；
   - `MRR`、`P@5` 不允许明显下降；
   - 冷启动与热查询延迟可接受。
5. 负样本不因 BM25 误召回。
6. 真实线上案例与法规检索可用。


