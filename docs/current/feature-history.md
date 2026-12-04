# 功能分离历史

> 状态：current  
> 最后核对：2026-12-04

## 为什么重建

PR #14 把文档、Tracker、CI、Provider Resilience、幂等、锁事务和 BM25 等 35 个 commit 串成一条链后一次性合入。重建后的 main 保留同样的最终代码树，但把每个功能线拆成独立 merge 节点。

旧 main 保存在 `archive/main-before-feature-split-2026-12-04`。

## PR #14 功能线

| 功能 | merge commit | 原始提交范围 |
|---|---|---|
| 文档与 Vision 评测 | `fbd3fbd` | `833e86e^..61da1cf` |
| 技术栈进阶计划 | `168d921` | `2b86c07` |
| 全链路 TraceId | `ac9e1c2` | `e48168a` |
| CI 与 Testcontainers | `3162bfb` | `51cf3f3^..281f292` |
| Provider Resilience | `47eb654` | `15cb964^..a0cffa1` |
| 隐患创建幂等 | `173508f` | `92009a4^..08d6636` |
| Redisson 锁与事务 | `e22353e` | `810bec4^..2f9bfb4` |
| BM25 检索 | `41870a4` | `e18ed81`、`da2d9f4`、`eb8be2a`、`df6d275`、`00b6a8c`、`6e2e145` |
| BM25 合并记录 | `3ebe84c` | `ea93cf3` |

## 后续独立节点

| 工作 | merge commit |
|---|---|
| 项目工作流与面试证据同步 | `029670f` |
| 仓库优化总计划 | `20638ca` |
| 分支与工作树清理 | `20f48b5` |
| GitHub 治理 | `c449052` |
| MinIO 安全版本更新 | `96ce9dc` |
| 前端安全依赖修复 | `5ea8602` |
| CI 与依赖可复现 | `d6df48f` |
| 当前仓库事实文档 | `a8dc3a8` |
| v0.1.0 发布准备 | `8178a7e` |
| Testcontainers f2 稳定性修复 | `35e5351` |
| 最终仓库审计 | `432ff4e` |

## 约束

- 不把 `history/*` 临时分支当作长期 ref；功能关系由 main 的 merge commit 保留。
- 需要重新查看单个功能时，以 merge commit 的 second parent 为入口。
- 功能分支合并后删除，不重新堆叠。
