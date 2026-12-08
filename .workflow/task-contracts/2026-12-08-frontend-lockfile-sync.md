# 前端锁文件同步任务契约

- 日期：2026-12-08
- 状态：已批准（用户指示"另外一个模型已经完成了，你现在可以动"）
- 分支与基线：`codex/chore-frontend-lockfile-sync`，基线 `origin/main` = `4e5fbea`

## 目标

让 `frontend/` 的 `npm ci` 在干净环境可用：`package.json` 与 `package-lock.json` 当前不同步，锁文件缺 `@emnapi/wasi-threads@1.2.3` 与 `tslib@2.9.1`。

## 验收标准

- [ ] `npm ci` 在 `frontend/` 退出码 0。
- [ ] `npm --prefix frontend test` 全部通过（基线 31 项）。
- [ ] `npm --prefix frontend run build` 通过。
- [ ] 改动仅限 `frontend/package-lock.json`（必要时含契约与报告），不改 `package.json` 依赖声明。
- [ ] 不提交 `node_modules`、`dist`、`.env`。

## 本次不做什么

- 不升级依赖版本，不改 `package.json`。
- 不改业务代码，不改后端。
- 不重新部署线上。

## 约束

- 只改 `frontend/package-lock.json` 与 `.workflow/` 记录。
- 不修改测试或构建配置来换取通过。

## 停止条件

- 验收标准全部有证据。
- 若锁文件差异远超"补齐缺失条目"（例如大面积重解析），停止并先确认。

## 验证方式

- 命令：`npm ci`、`npm --prefix frontend test`、`npm --prefix frontend run build`
- 预期：三者均退出码 0，测试 31/31。
- 证据路径：`.workflow/evidence/2026-12-08-frontend-lockfile-sync-report.md`