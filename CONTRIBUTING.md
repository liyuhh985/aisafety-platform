# Contributing

## 分支

- 从最新 `origin/main` 拉出 `codex/<type>-<topic>`。
- 一个分支只做一个主题，默认不超过 10 个 commit、20 个文件。
- 合并后删除本地和远端分支，不把已合并分支当作存档。

## 提交

使用 Conventional Commits：

- `feat:`
- `fix:`
- `test:`
- `docs:`
- `chore:`

## 验证

提交前运行与改动范围匹配的检查：

```powershell
mvn -B test
cd ai-module
python -m pytest -q --ignore=tests/test_memory_store.py
cd ..\frontend
npm ci
npm test
npm run build
```

Testcontainers IT 由 GitHub Actions 执行。文档改动至少运行 `git diff --check`。

## PR

- 在 PR 中写明基线 commit、任务分支和验证证据。
- 不修改测试、Linter 或构建配置来绕过检查。
- 未完成项和已知边界必须留在完成报告中。
- 真实凭据和本地绝对路径不得进入仓库。
