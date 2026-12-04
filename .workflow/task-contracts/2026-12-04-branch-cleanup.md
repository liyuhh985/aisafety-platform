# 仓库分支与工作树清理任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@2131d78`
- 任务分支：`codex/chore-repo-cleanup`
- 工作树：`E:\java\newProject-worktrees\repo-optimization-plan`
- 合并后清理：删除本地分支、删除远端分支、移除工作树

## 目标

归档 4 条未合并工作线，清理所有已合并本地/远端分支和旧工作树，把仓库活动状态收敛到 main 与当前任务分支。

## 验收标准

- [x] 4 条未合并线均有本地和远端 annotated archive tag。
- [x] 所有已合并 feature 本地分支已删除。
- [x] 所有远端 feature 分支已删除。
- [x] 旧工作树已移除，只剩主工作树和当前任务工作树。
- [x] 原主工作树切回最新 main，29 项旧内容有独立备份。
- [x] 本地 main 与 origin/main 一致。
- [x] provider-resilience 旧分支已删除。

## 本次不做什么

- 不重写 main 历史。
- 不修改业务代码。
- 不删除 archive tag。

## 约束

- 删除未合并分支前必须确认 tag 已推送。
- 删除工作树前确认路径。
- 保留当前任务工作树供 C 使用。

## 停止条件

- 分支、工作树和 tag 状态有证据。
- 清理报告已写入。

## 验证方式

- 命令：`git branch -a -vv`
- 预期结果：本地仅 main 和任务分支；远端仅 origin/main。
- 命令：`git worktree list`
- 预期结果：仅主工作树和当前任务工作树。
- 命令：`git ls-remote --tags origin`
- 预期结果：4 个 archive tag 存在。
- 证据路径：`.workflow/evidence/2026-12-04-branch-cleanup.md`
