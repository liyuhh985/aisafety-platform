# 仓库分支与工作树清理证据

- 日期：2026-12-04
- 基线：`origin/main@2131d78`
- 任务分支：`codex/chore-repo-cleanup`

## Archive tags

- `archive/address-flow-plan-2026-12-04` -> `a22f568`
- `archive/bm25-retrieval-2026-12-04` -> `d81c9ad`
- `archive/rag-rerank-experiment-2026-12-04` -> `1b829d1`
- `archive/rerank-production-integration-2026-12-04` -> `e8c480c`
- 4 个 tag 均已推送到 origin。

## 分支清理

- 本地已删除 19 条已合并 feature 和 4 条已归档未合并线。
- 远端已删除全部 feature 分支，只保留 `origin/main`。
- 本地只保留 `main` 和 `codex/chore-repo-cleanup`，二者都指向 `origin/main@2131d78`。
- 原主工作树的 `codex/provider-resilience` 已删除。

## 工作树清理

- 移除 8 个旧 worktree。
- 当前只剩：
  - `E:\java\newProject`，`main@2131d78`
  - `E:\java\newProject-worktrees\repo-optimization-plan`，`codex/chore-repo-cleanup@2131d78`
- 原主工作树的 29 项内容已备份到：
  - `E:\MyProjects\personal-workflow\local\newProject-precleanup-2026-12-04`
- `.agents/` 保留在主工作树，并加入本地 `.git/info/exclude`。

## 清理前证据

- `.workflow/evidence/2026-12-04-worktrees-before.txt`
- `.workflow/evidence/2026-12-04-branches-before.txt`
- `.workflow/evidence/2026-12-04-branches-merged.txt`

## 验证

- `git branch -a -vv`：本地仅 main + 当前任务分支，远端仅 origin/main。
- `git worktree list`：仅 2 个工作树。
- `git ls-remote --tags origin`：4 个 archive tag 存在。
