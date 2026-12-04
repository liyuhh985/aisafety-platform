# 前端同步到 Git 任务契约

- 日期：2026-12-01
- 状态：已批准（用户选择“从 origin/main 切 codex/frontend-polish，把完整前端提交”）
- 背景：线上站点已运行本地新版前端，但代码只存在于未跟踪的 `.frontend-latest/`，Git 无提交记录。

## 目标

从 `origin/main` 创建 `codex/frontend-polish` 分支，把当前线上所运行的前端源码完整提交并推送到 GitHub，使线上版本与 Git 一致。

## 验收标准

- [ ] 新分支基于 `origin/main`，仅包含 `frontend/` 的改动。
- [ ] 本地 `.env`、`.env.production`、`node_modules`、`dist` 未被提交。
- [ ] 新工作树中 `npm ci` 与 `npm run build` 通过，测试通过。
- [ ] 推送后 `origin/codex/frontend-polish` 存在，且其 `frontend/` 与本地 `.frontend-latest` 一致。
- [ ] 不修改当前工作区 `codex/opendesign-model-switch` 的任何文件。

## 本次不做什么

- 不改后端、不改 `pom.xml`、不改 `docs/interview/`。
- 不把 `.workflow/`、`.agents/`、`.github/` 等未跟踪目录带进提交。
- 不合并到 `main`，不做线上重新部署。

## 约束

- 只在 `frontend/` 下提交；提交前逐项核对暂存清单。
- 不提交密钥文件与构建产物。
- 不删除 `origin/main` 上除此之外的前端文件。

## 停止条件

- 验收标准全部有证据，或推送失败时停止并报告。
- 出现 `frontend/` 以外的改动被暂存时立即停止。

## 验证方式

- 命令：`npm ci && npm run build && node --test tests/*.test.mjs`
- 预期：构建成功，测试全部通过。
- 命令：`git status --short`、`git diff --cached --stat`
- 预期：仅有 `frontend/` 下的改动，无 `.env`。
- 证据路径：`.workflow/evidence/2026-12-01-frontend-sync-report.md`