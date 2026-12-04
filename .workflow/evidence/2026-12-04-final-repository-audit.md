# 最终仓库审计

- 日期：2026-12-04
- last audited main：`7d62f94`
- 说明：v0.1.0 之后的文档、审计和测试稳定性提交都是追加提交；后续 docs-only merge 可能继续推进 main。
- v0.1.0 tag：`8178a7e`（发布准备 merge）
- 发布后 main 仅新增文档审计和测试稳定性修复
- release：`v0.1.0`
- release URL：https://github.com/liyuhh985/aisafety-platform/releases/tag/v0.1.0

## 分支与工作树

- 本地分支：仅 `main`
- 远端分支：仅 `origin/main`
- 工作树：仅 `E:\java\newProject`
- 临时 history、feature、dependabot 分支均已删除

## Tag

- `v0.1.0`
- `archive/main-before-feature-split-2026-12-04`
- `archive/address-flow-plan-2026-12-04`
- `archive/bm25-retrieval-2026-12-04`
- `archive/rag-rerank-experiment-2026-12-04`
- `archive/rerank-production-integration-2026-12-04`

## GitHub

- Open PR：0
- Open Dependabot alerts：0
- Community health：100%
- License：MIT
- 已有：README、CONTRIBUTING、SECURITY、CODE_OF_CONDUCT、PR template、Issue forms、Dependabot
- main protection：
  - 禁止 force push
  - 禁止删除
  - 要求 PR
  - 要求 four checks
  - conversation resolution
  - approval 数 0（当前单人维护；增加协作者后改为 1）

## CI

- last audited main CI Run `47346531852`：success。

- Java Unit & Testcontainers IT
- Python Offline Deterministic Suite
- Frontend Build & Test
- Docs Link Check
- GitGuardian Security Checks

## 发布后补充

- `HazardCreateFaultInjectionIT.f2` 已改为等待 Rabbit listener 和 queue consumer ready，连续 Java CI 通过。
- `CODE_OF_CONDUCT.md` 已合入，Community health 达到 100%。

## 已知边界

- Dependency Review workflow 暂未启用：GitHub Dependency Graph 不支持当前仓库。
- 分组 minor/patch Dependabot PR 已关闭，留给后续独立兼容窗口。
- Testcontainers f2 曾出现一次时序波动，重跑通过。
