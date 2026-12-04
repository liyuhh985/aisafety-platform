# 最终仓库审计

- 日期：2026-12-04
- main：`8178a7e`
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
- Community health：85%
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

- Java Unit & Testcontainers IT
- Python Offline Deterministic Suite
- Frontend Build & Test
- Docs Link Check
- GitGuardian Security Checks

## 已知边界

- Dependency Review workflow 暂未启用：GitHub Dependency Graph 不支持当前仓库。
- 分组 minor/patch Dependabot PR 已关闭，留给后续独立兼容窗口。
- Testcontainers f2 曾出现一次时序波动，重跑通过。
