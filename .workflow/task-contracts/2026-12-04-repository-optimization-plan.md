# 仓库一次性优化总计划任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@15857c5`
- 任务分支：`codex/docs-repo-optimization-plan`
- 工作树：`E:\java\newProject-worktrees\repo-optimization-plan`
- 合并后清理：删除本地任务分支、删除远端任务分支、移除工作树

## 目标

产出一份可执行、可验证、可回滚的仓库优化总计划，把历史拆分、脏工作区迁移、分支与工作树清理、GitHub 治理、CI 可复现性、文档失真和发布收尾统一到一个按依赖排序的执行文档中。

## 验收标准

- [x] 计划记录当前仓库事实和证据来源。
- [x] 计划覆盖历史按功能拆分与影子分支验证。
- [x] 计划覆盖当前 29 项未提交内容的安全迁移。
- [x] 计划覆盖分支、双胞胎分支、未合并线和 9 个工作树的清理顺序。
- [x] 计划覆盖 GitHub 分支保护、模板、License、SECURITY、Dependabot、Topics 和 release。
- [x] 计划覆盖 CI 前端缺失、Java 重复测试、Python 依赖漂移和版本固定。
- [x] 计划覆盖 README 失效链接、过期 CI 表述和文档链接检查。
- [x] 计划包含验收矩阵、停止条件和回滚方案。
- [x] `git diff --check` 通过，文件为 UTF-8 无 BOM、LF 换行。

## 本次不做什么

- 不修改业务代码、测试、Linter 或构建配置。
- 不直接 force-push `main`。
- 不删除任何现有分支、tag 或工作树。
- 不提交主工作树的 29 项未提交内容。
- 不提交个人 `.agents/` 和硬编码本机路径的 `AGENTS.md`。
- 不为 `personal-workflow` 创建远端，除非用户后续明确批准仓库名和可见性。

## 约束

- 后续工作必须从 `origin/main` 拉出独立分支。
- 历史重建的最终 tree hash 必须等于 `origin/main@15857c5^{tree}`。
- 删除未合并分支前必须推送 archive tag。
- 删除工作树前必须确认绝对路径在允许目录内。
- 不使用 `git add .` 混合提交。
- 任何阶段失败都停止后续阶段并保留证据。

## 停止条件

- 总计划写入 `docs/superpowers/plans/2026-12-04-repository-optimization.md`。
- `git diff --check` 退出码为 0。
- Markdown 文件为 UTF-8 无 BOM、LF 换行。
- 任务契约、总计划、完成报告互相引用。

## 验证方式

- 命令：`git diff --check`
- 预期结果：无输出，退出码 0。
- 命令：UTF-8/BOM/CRLF 检查脚本
- 预期结果：全部通过。
- 证据路径：`.workflow/evidence/2026-12-04-repository-optimization-plan.md`
