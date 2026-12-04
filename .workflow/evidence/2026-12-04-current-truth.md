# 当前仓库事实文档验证证据

- 日期：2026-12-04
- 基线：`origin/main@d6df48f`
- 任务分支：`codex/docs-current-truth`

## 结果

- 新增仓库操作规范与功能分离历史。
- `docs/current/README.md`、`docs/README.md`、根 `README.md` 均加入索引。
- `node scripts/check-docs-links.mjs`：20 个 Markdown 文件，链接全部有效。
- `git diff --check`：无空白错误。
