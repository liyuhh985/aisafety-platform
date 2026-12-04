# 仓库操作与功能历史文档任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@d6df48f`
- 任务分支：`codex/docs-current-truth`
- 工作树：`E:\java\newProject`
- 合并后清理：删除本地和远端分支

## 目标

把当前分支、PR、checks、清理、归档、发布规范和功能分离历史写入 `docs/current`，并同步所有索引与 README。

## 验收标准

- [x] 新增 `docs/current/repository-operations.md`。
- [x] 新增 `docs/current/feature-history.md`。
- [x] `docs/current/README.md`、`docs/README.md` 和根 README 已索引新文档。
- [x] Markdown 相对链接检查通过。
- [x] 文档只记录已验证事实，不声称未完成发布。

## 本次不做什么

- 不修改业务代码。
- 不创建 release。
- 不修改 main 保护规则。

## 约束

- 文档使用 UTF-8、LF。
- 当前事实以代码、Git 历史、workflow 和 GitHub API 为准。

## 停止条件

- Docs Link Check 通过。
- 文档索引完整。
- PR 合并后分支清理。

## 验证方式

- 命令：`node scripts/check-docs-links.mjs`
- 命令：`git diff --check`
- 证据路径：`.workflow/evidence/2026-12-04-current-truth.md`
