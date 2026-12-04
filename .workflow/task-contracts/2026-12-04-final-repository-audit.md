# 最终仓库审计任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@8178a7e`
- 任务分支：`codex/docs-final-audit`
- 合并后清理：删除本地和远端分支

## 目标

完成 A-G 总收尾，核对最终 refs、release、分支保护、安全告警和 community profile，并写入最终审计证据与项目状态。

## 验收标准

- [x] 最终审计记录 main、tag、release、分支、工作树、保护规则、open PR 和 alerts。
- [x] `v0.1.0` release 存在并指向 main。
- [x] Community health 提升到 85%。
- [x] CODE_OF_CONDUCT 已添加。
- [x] 项目状态更新为 A-G 完成、release 完成、无阻塞。
- [x] Docs Link Check 和 main CI 通过。

## 本次不做什么

- 不升级 major 依赖。
- 不启用 Dependency Review，直到 Dependency Graph 可用。

## 验证方式

- 命令：`node scripts/check-docs-links.mjs`
- 命令：`gh release view v0.1.0`
- 命令：`gh pr checks`
- 证据路径：`.workflow/evidence/2026-12-04-final-repository-audit.md`
