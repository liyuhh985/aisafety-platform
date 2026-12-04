# 文档与工作流状态同步验证证据

- 日期：2026-12-04
- 任务契约：`.workflow/task-contracts/2026-12-04-docs-workflow-sync.md`
- 基线：`origin/main@15857c5`
- 任务分支：`codex/docs-workflow-sync`
- 工作树：`E:\java\newProject-worktrees\docs-workflow-sync`

## 迁移范围

- 源工作树 29 项未提交内容中，27 条项目文档路径全部迁移到新 worktree。
- `.agents/` 保持本地，不进入提交。
- 原硬编码本机路径的 `AGENTS.md` 替换为使用 `PERSONAL_WORKFLOW_ROOT` 的通用入口。
- 3 个已在 `origin/main` 完成的历史计划/契约未被旧分支版本回退。
- 面试文档中的字面量 `\n` 和个人绝对路径已清理。
- Secrets 正则扫描：0 个疑似真实凭据文件。

## 本地测试

### Java 单测

- 命令：`E:\java\tools\apache-maven-3.9.16\bin\mvn.cmd -B test`
- 退出码：0
- 结果：`BUILD SUCCESS`；`safety-service` 106 项、`safety-web` 86 项，共 192 项单测通过。
- 说明：本机未安装 Docker，因此 Testcontainers IT 改由 GitHub Actions 执行。

### Python 离线套件

- 命令：`python -m pytest -q --ignore=tests/test_memory_store.py`
- 退出码：0
- 结果：`1190 passed, 3 skipped, 6 subtests passed in 34.91s`。

### 前端

- 命令：`npm ci`
- 退出码：0
- 命令：`npm test`
- 退出码：0
- 结果：23 项测试全部通过。
- 命令：`npm run build`
- 退出码：0
- 结果：Vite 生产构建成功。

### 格式

- 命令：`git diff --check`
- 退出码：0
- 结果：无空白错误。

## 待 CI 验证

- PR #16：https://github.com/liyuhh985/aisafety-platform/pull/16
- Java CI Run `47308991083`：`Java Unit & Testcontainers IT` pass，1m44s。
- Python CI Run `47308991083`：`Python Offline Deterministic Suite` pass，38s。
- GitGuardian Security Checks：pass。
- 另一次 push 触发 Run `47308986154` 也全绿；同一提交为消除重复运行后续会收紧 CI。
