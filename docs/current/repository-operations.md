# 仓库操作规范

> 状态：current  
> 最后核对：2026-12-04

## 1. 基线

- 所有开发任务从最新 `origin/main` 拉出。
- 分支名使用 `codex/<type>-<topic>`，`type` 取 `feat`、`fix`、`docs`、`test`、`chore`。
- 一个分支只做一个主题，默认不超过 10 个 commit、20 个文件。
- 需要依赖其他分支时最多叠 1 层，并在 PR 写明依赖和合并顺序。

## 2. PR 与检查

main 受以下保护：

- 必须通过 PR。
- 禁止 force push。
- 禁止删除分支。
- 要求 conversation resolution。
- 要求四个 checks：
  - `Java Unit & Testcontainers IT`
  - `Python Offline Deterministic Suite`
  - `Frontend Build & Test`
  - `Docs Link Check`

当前仓库只有维护者一个账号，因此 approval 数设为 0；管理员权限仍允许紧急绕过。增加第二名维护者后，应改为至少 1 个 approval。

## 3. 本地验证

```powershell
cmd /c mvnw.cmd -B test
cd ai-module
python -m pytest -q --ignore=tests/test_memory_store.py
cd ..\frontend
npm ci --legacy-peer-deps
npm test
npm run build
cd ..
node scripts/check-docs-links.mjs
git diff --check
```

完整 Java `verify` 包含 Testcontainers IT，由 GitHub Actions 执行。本机没有 Docker 时不要把 `mvn test` 冒充为 `verify`。

## 4. 合并后清理

```powershell
git fetch origin --prune
git branch --merged origin/main
git worktree list
```

- 合并后删除本地和远端分支。
- 删除对应 worktree。
- 已合并分支不保留为存档。
- 实验、失败门禁和未采用方案使用 `archive/<topic>-<date>` tag 加 `.workflow/evidence/` 保存。
- 发布使用 annotated tag 和 GitHub Release。

## 5. 当前归档

- `archive/main-before-feature-split-2026-12-04`：PR #14 单链历史替换前的 main。
- `archive/address-flow-plan-2026-12-04`
- `archive/bm25-retrieval-2026-12-04`
- `archive/rag-rerank-experiment-2026-12-04`
- `archive/rerank-production-integration-2026-12-04`

## 6. 安全

- Secret Scanning 和 Push Protection 已开启。
- Dependabot security updates 已开启。
- 凭据泄露时应轮换凭据并清理历史，不只删除当前文件。
- `main` 不允许直接提交或强制改写。
