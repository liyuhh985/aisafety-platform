# 文档与工作流状态同步任务契约

- 日期：2026-12-04
- 状态：已完成本地验证
- 基线：`origin/main@15857c5`
- 任务分支：`codex/docs-workflow-sync`
- 工作树：`E:\java\newProject-worktrees\docs-workflow-sync`
- 依赖分支与合并顺序：无
- 合并后清理：删除本地分支、删除远端分支、移除工作树

## 目标

把主工作树中 29 项未提交内容安全迁移到基于 `origin/main` 的独立分支，保留项目文档、证据和任务契约，排除个人 `.agents/`，并把硬编码本机路径的 `AGENTS.md` 替换为通用入口。

## 验收标准

- [x] 所有项目文档、证据和任务契约按精确路径迁移。
- [x] `.agents/` 不进入提交。
- [x] `AGENTS.md` 使用 `PERSONAL_WORKFLOW_ROOT`，不含本机绝对路径。
- [x] 迁移后工作区只包含本任务文件。
- [x] 整体 Java、Python、前端测试通过。
- [x] 文档编码和空白检查通过。

## 本次不做什么

- 不修改业务代码。
- 不清理旧分支、工作树或 tag。
- 不重写历史。
- 不修改 CI、README 或 GitHub 设置。

## 约束

- 只 stage 明确列出的文档和入口文件。
- 不覆盖 `origin/main` 上已有的代码和 frontend。
- 发现未识别文件或路径冲突时停止。

## 停止条件

- 验收标准全部有证据。
- 任务分支已提交并推送。
- 完成报告和项目状态已更新。

## 验证方式

- 命令：`git status --short --branch`
- 预期结果：只出现迁移后的文档改动。
- 命令：`mvn -B verify`
- 预期结果：Java 单测和 Testcontainers IT 通过。
- 命令：`python -m pytest -q --ignore=tests/test_memory_store.py`
- 预期结果：Python 离线套件通过。
- 命令：`npm ci && npm test && npm run build`
- 预期结果：前端测试和构建通过。
- 证据路径：`.workflow/evidence/2026-12-04-docs-workflow-sync.md`
