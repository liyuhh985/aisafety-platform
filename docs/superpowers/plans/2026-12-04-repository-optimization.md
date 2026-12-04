# 城市安全隐患平台仓库一次性优化实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不改变当前 `origin/main@15857c5` 最终代码树的前提下，完成历史按功能拆分、脏工作区迁移、分支与工作树清理、GitHub 治理、CI 可复现性、文档修复和首个发布。

**Architecture:** 先保护现有改动，再清理已合并分支和旧工作树，然后在影子分支重建功能分离历史并校验 tree hash，最后才决定是否替换 `main`。GitHub 治理、CI、README 和 release 按依赖顺序执行，每批从当时的 `origin/main` 拉短分支。

**Tech Stack:** Git worktree、GitHub CLI/API、GitHub Actions、Maven、Java 21、Python 3.11、Vue 3、Vite、npm、Markdown。

## Global Constraints

- 稳定基线：`origin/main@15857c5a98d2b0ad2ca63c0b8a000736e731c5b8`。
- 历史重建最终 tree 必须严格等于 `15857c5^{tree}`，否则停止且不推送。
- 不直接 force-push `main`；先推送候选分支和旧主干 archive tag，用户单独批准后再执行 `--force-with-lease`。
- 当前主工作树有 29 项未提交内容，必须先在独立工作树中安全迁移。
- 已合并分支不是存档；未合并实验先推送 archive tag，再删除活动分支。
- 删除工作树前确认绝对路径在 `E:\java\newProject-*`、`E:\java\newProject-worktrees\*` 或明确临时目录内。
- 不把个人 `.agents/` 和硬编码本机路径的 `AGENTS.md` 提交到公开仓库。
- 每批一主题，从最新 `origin/main` 拉出 `codex/<type>-<topic>` 分支。
- 每批结束记录命令、退出码、证据路径和剩余风险。
- 不使用 `git add .`；只 stage 本批明确列出的文件。
- Secrets、tree mismatch、测试失败或越界删除任一命中即停止。

---

## 0. 当前事实基线

### Git 与工作树

- `origin/main`：`15857c5`。
- 主工作树在已合并的 `codex/provider-resilience@a0cffa1`，不是 `origin/main`。
- 主工作树当前 checkout 没有根 `README.md` 和 `frontend/`，说明旧分支已缺少远端主线内容，不能继续开发。
- 主工作树 29 项未提交，涉及 `.workflow/project-status.md`、`.workflow/evidence/`、`.workflow/task-contracts/`、`docs/current/`、`docs/interview/`、`AGENTS.md`、`.agents/` 和 1 份 Superpowers 计划。
- 本地 25 条分支：19 条 feature 已合并，4 条未合并，另有 `main`。
- 未合并线：`address-flow-plan`、`bm25-retrieval`、`rag-rerank-experiment`、`rerank-production-integration`。
- 双胞胎分支：`fix-missing-question-target` 与 `fix-slot-negation-scope` 同为 `137477b`；`fix-clause-scoped-negation` 与 `fix-multihazard-state` 同为 `b6b5e10`。
- 9 个工作树：5 个在已合并分支，3 个在未合并分支，1 个是临时 detached worktree，状态含 500 个删除项。
- `bm25-retrieval` 是 `address-flow-plan` 的前 3 个提交；BM25 已由 `origin/main` 的 `da2d9f4` 取代。
- 本地 `main` 落后 `origin/main` 40 个提交。
- 仓库对象库约 26 MiB；最大 tracked blob 约 835 KiB，是证据截图，目前不需要 Git LFS。

### PR #14 历史形状

PR #14 有 35 个提交，内容大体按主题分组，但被串成一条链并一次性合入。

| 功能线 | 原始提交范围 | 目标 |
|---|---|---|
| 文档整理与 Vision 评测 | `833e86e^..61da1cf` | 独立 merge |
| 技术栈进阶计划 | `2b86c07` | 独立 merge |
| 全链路 TraceId | `e48168a` | 独立 merge |
| CI 与 Testcontainers | `51cf3f3^..281f292` | 独立 merge |
| Provider Resilience | `15cb964^..a0cffa1` | 独立 merge |
| 隐患创建幂等 | `92009a4^..08d6636` | 独立 merge |
| Redisson 锁与事务 | `810bec4^..2f9bfb4` | 独立 merge |
| BM25 检索 | `e18ed81`、`da2d9f4`、`eb8be2a`、`df6d275`、`00b6a8c`、`6e2e145` | 独立 merge |
| PR #15 合并记录 | `ea93cf3` | 最后 docs merge |

`4ad1468` 是 PR #14 内部同步 main 的 merge，不迁移；按功能顺序合并到重建主干替代它。

### GitHub 与工程事实

- 仓库 `liyuhh985/aisafety-platform` 为 public，默认 `main`，无 open PR。
- `main` 无分支保护，允许直接 push 和 force-push。
- 无 tag、release、License、CONTRIBUTING、SECURITY、PR template、Issue template。
- Community health：28%；Topics 为空；Dependabot security updates 关闭。
- Secret scanning 与 push protection 已开启；non-provider patterns 和 validity checks 关闭。
- README 有 4 个失效链接：`docs/current/architecture.md`、`ai-assistant-sse-contract.md`、`ai-hazard-create-mq.md`、`hazard-lifecycle.md`。
- README 写“当前未包含 CI/CD 工作流”，与现有 `.github/workflows/ci.yml` 矛盾。
- CI 只有 Java 和 Python，没有 frontend job。
- Java job 先 `mvn test` 再 `mvn verify`，Surefire 单测执行两遍。
- Python CI 额外安装 `python-dotenv json-repair pytest httpx`，与 `requirements.txt` 不一致。
- Python 依赖多为范围版本，无 lock；无 Maven Wrapper、Node 版本文件、Dependabot 或 dependency review。
- Secrets 正则扫描只命中 `.env.example` 占位值和测试 JWT，未发现真实 provider token 或私钥。

---

## 1. 执行顺序

1. 保护当前 29 项未提交内容。
2. 归档未合并实验线，清理已合并分支、双胞胎分支和旧工作树。
3. 影子重建功能分离历史，校验 tree hash 并跑完整 CI。
4. 用户单独批准后替换 `main`，保留旧主干 tag。
5. 添加 GitHub 模板、License、SECURITY、Dependabot 和分支保护。
6. 修 CI、依赖可复现性和文档链接。
7. 发布 `v0.1.0` 并做最终审计。

---

## 2. Work Package A：保护当前未提交内容

**Goal:** 把 29 项未提交内容迁移到基于 `origin/main` 的独立分支，区分项目文档与本地个人工作流文件。

**Files:** 新建 `E:\java\newProject-worktrees\docs-workflow-sync` 和 `codex/docs-workflow-sync`；迁移 `.workflow/` 文档、`docs/current/`、`docs/interview/`、1 份 Superpowers 计划；创建通用 `AGENTS.md`；`.agents/` 保持本地。

- [ ] **Step 1: 创建独立 worktree**

```powershell
cd E:\java\newProject
git fetch origin --prune
git worktree add -b codex/docs-workflow-sync E:\java\newProject-worktrees\docs-workflow-sync origin/main
git -C E:\java\newProject-worktrees\docs-workflow-sync status --short --branch
```

Expected: 新 worktree 干净，HEAD 为 `origin/main`。

- [ ] **Step 2: 逐路径复制项目文档**

```powershell
$src = 'E:\java\newProject'
$dst = 'E:\java\newProject-worktrees\docs-workflow-sync'
Copy-Item -LiteralPath "$src\.workflow\project-status.md" -Destination "$dst\.workflow\project-status.md" -Force
Copy-Item -LiteralPath "$src\.workflow\evidence\*" -Destination "$dst\.workflow\evidence\" -Force
Copy-Item -LiteralPath "$src\.workflow\task-contracts\*" -Destination "$dst\.workflow\task-contracts\" -Force
Copy-Item -LiteralPath "$src\docs\current\evaluation-observability-testing.md" -Destination "$dst\docs\current\evaluation-observability-testing.md" -Force
Copy-Item -LiteralPath "$src\docs\current\interview-fact-card.md" -Destination "$dst\docs\current\interview-fact-card.md" -Force
Copy-Item -LiteralPath "$src\docs\interview\2026-11-29-tech-stack-advancement-plan.md" -Destination "$dst\docs\interview\2026-11-29-tech-stack-advancement-plan.md" -Force
Copy-Item -LiteralPath "$src\docs\interview\README.md" -Destination "$dst\docs\interview\README.md" -Force
Copy-Item -LiteralPath "$src\docs\interview\interview-progress.md" -Destination "$dst\docs\interview\interview-progress.md" -Force
Copy-Item -LiteralPath "$src\docs\superpowers\plans\2026-12-02-hazard-create-ai-request-id-lookup.md" -Destination "$dst\docs\superpowers\plans\2026-12-02-hazard-create-ai-request-id-lookup.md" -Force
```

- [ ] **Step 3: 检查迁移范围**

```powershell
cd E:\java\newProject-worktrees\docs-workflow-sync
git status --short
git diff --stat
```

Expected: 只出现明确列出的文档和证据；没有 `.agents/`、业务源码、配置或临时产物。

- [ ] **Step 4: 创建通用 AGENTS.md**

```markdown
# Project Agent Entry

Read the personal workflow root from `PERSONAL_WORKFLOW_ROOT`.

If it is not set, stop and ask the user; do not guess a local path.

Before coding or learning, read `%PERSONAL_WORKFLOW_ROOT%\CORE.md` and choose exactly one mode.
Never commit API keys, local user paths, private interview records, or generated runtime artifacts.
```

- [ ] **Step 5: 验证并提交**

```powershell
git diff --check
git add .workflow docs AGENTS.md
git commit -m "docs: sync project workflow and interview evidence"
```

- [ ] **Step 6: 推送并创建 PR**

```powershell
git push -u origin codex/docs-workflow-sync
gh pr create --base main --head codex/docs-workflow-sync --title "docs: sync project workflow and interview evidence" --body "Migrates verified project workflow documents and evidence from the stale local worktree without changing application code."
```

---

## 3. Work Package B：归档未合并线并清理分支与工作树

**Goal:** 活动状态回到“main + 当前任务分支”，所有未合并线由远端 tag 保留。

- [ ] **Step 1: 记录清理前状态**

```powershell
git fetch origin --prune
git worktree list --porcelain | Set-Content .workflow/evidence/2026-12-04-worktrees-before.txt
git branch -a -vv | Set-Content .workflow/evidence/2026-12-04-branches-before.txt
git branch --merged origin/main | Set-Content .workflow/evidence/2026-12-04-branches-merged.txt
```

- [ ] **Step 2: 给 4 条未合并线打 archive tag**

```powershell
git tag -a archive/address-flow-plan-2026-12-04 codex/address-flow-plan -m "Archive address flow plan"
git tag -a archive/bm25-retrieval-2026-12-04 codex/bm25-retrieval -m "Archive BM25 prototype superseded by da2d9f4"
git tag -a archive/rag-rerank-experiment-2026-12-04 codex/rag-rerank-experiment -m "Archive rerank lab experiment"
git tag -a archive/rerank-production-integration-2026-12-04 codex/rerank-production-integration -m "Archive failed production rerank gate"
git push origin archive/address-flow-plan-2026-12-04 archive/bm25-retrieval-2026-12-04 archive/rag-rerank-experiment-2026-12-04 archive/rerank-production-integration-2026-12-04
```

- [ ] **Step 3: 决策 address-flow-plan 是否有未合功能**

```powershell
git diff --stat origin/main...codex/address-flow-plan
git diff origin/main...codex/address-flow-plan -- ai-module/tools/amap_geo.py ai-module/core/skill_router.py ai-module/core/assistant_graph.py
```

若服务端地址搜索降级和 skill routing 解耦仍是产品需求，创建 `codex/fix-address-flow-backend`，只 cherry-pick 对应提交；否则 archive tag 即最终归属。

- [ ] **Step 4: 移除旧 worktree**

```powershell
git worktree remove E:\java\newProject-taxonomy-main-integration
git worktree remove E:\java\newProject-worktrees\bm25-main-merge-record
git worktree remove E:\java\newProject-worktrees\bm25-mainline-integration
git worktree remove E:\java\newProject-worktrees\hazard-create-ai-idempotency
git worktree remove E:\java\newProject-worktrees\hazard-lock-tx-boundary
git worktree remove --force C:\Users\21556\AppData\Local\Temp\aisafety-main-merge-20261124T224212
git worktree prune
```

- [ ] **Step 5: 删除已合并和双胞胎本地分支**

```powershell
$keep = @('main', 'codex/docs-repo-optimization-plan', 'codex/docs-workflow-sync')
git for-each-ref refs/heads --merged origin/main --format='%(refname:short)' |
  Where-Object { $_ -notin $keep } |
  ForEach-Object { git branch -d $_ }
```

- [ ] **Step 6: 删除远端已合并 feature**

```powershell
$mergedRemote = git branch -r --merged origin/main --format='%(refname:short)' |
  Where-Object { $_ -notmatch 'origin/HEAD|origin/main' }
foreach ($branch in $mergedRemote) {
  git push origin --delete ($branch -replace 'origin/', '')
}
```

- [ ] **Step 7: 验证 tag 可恢复**

```powershell
git show-ref --tags archive/
git ls-remote --tags origin | Select-String 'archive/'
```

Expected: 4 个 archive tag 本地和远端都存在。

---

## 4. Work Package C：影子分支重建功能分离历史

**Goal:** 从 PR #13 合并点 `747842c` 开始，把 PR #14 重排为 9 个独立功能 merge 和 1 个完成记录 merge；最终代码树不改。

- [ ] **Step 1: 创建影子分支**

```powershell
cd E:\java\newProject-worktrees\repo-optimization-plan
git fetch origin --prune
git switch -c codex/history-feature-split 747842c
git status --short --branch
```

- [ ] **Step 2: 按功能逐一重建**

每个功能都用相同模式：从当前影子主干拉 `history/*` 分支，cherry-pick 原始范围，回到影子主干执行 `merge --no-ff`。

```powershell
git switch -c history/docs-vision-eval codex/history-feature-split
git cherry-pick 833e86e^..61da1cf
git switch codex/history-feature-split
git merge --no-ff history/docs-vision-eval -m "merge: add project docs and vision evaluation workflow"

git switch -c history/docs-tech-stack codex/history-feature-split
git cherry-pick 2b86c07
git switch codex/history-feature-split
git merge --no-ff history/docs-tech-stack -m "merge: add technical advancement plan"

git switch -c history/feat-trace-e2e codex/history-feature-split
git cherry-pick e48168a
git switch codex/history-feature-split
git merge --no-ff history/feat-trace-e2e -m "merge: add end-to-end trace propagation"

git switch -c history/test-ci-testcontainers codex/history-feature-split
git cherry-pick 51cf3f3^..281f292
git switch codex/history-feature-split
git merge --no-ff history/test-ci-testcontainers -m "merge: add CI and Testcontainers integration suite"

git switch -c history/feat-provider-resilience codex/history-feature-split
git cherry-pick 15cb964^..a0cffa1
git switch codex/history-feature-split
git merge --no-ff history/feat-provider-resilience -m "merge: add provider resilience and failover"

git switch -c history/fix-hazard-idempotency codex/history-feature-split
git cherry-pick 92009a4^..08d6636
git switch codex/history-feature-split
git merge --no-ff history/fix-hazard-idempotency -m "merge: fix concurrent hazard request idempotency"

git switch -c history/fix-hazard-lock-tx codex/history-feature-split
git cherry-pick 810bec4^..2f9bfb4
git switch codex/history-feature-split
git merge --no-ff history/fix-hazard-lock-tx -m "merge: enforce hazard lock and transaction boundary"

git switch -c history/feat-bm25-retrieval codex/history-feature-split
git cherry-pick e18ed81
git cherry-pick da2d9f4
git cherry-pick eb8be2a
git cherry-pick df6d275
git cherry-pick 00b6a8c
git cherry-pick 6e2e145
git switch codex/history-feature-split
git merge --no-ff history/feat-bm25-retrieval -m "merge: add cached BM25 retrieval"

git switch -c history/docs-bm25-merge-record codex/history-feature-split
git cherry-pick ea93cf3
git switch codex/history-feature-split
git merge --no-ff history/docs-bm25-merge-record -m "merge: record BM25 mainline completion"
```

Expected: 9 条功能分支各产生一个 merge；原始 `4ad1468` 不迁移。

- [ ] **Step 3: 校验最终代码树完全一致**

```powershell
$candidateTree = git rev-parse codex/history-feature-split^{tree}
$mainTree = git rev-parse origin/main^{tree}
if ($candidateTree -ne $mainTree) { throw "tree mismatch: stop before push" }
git diff --exit-code origin/main codex/history-feature-split
```

Expected: tree hash 相同，diff 退出码 0。

- [ ] **Step 4: 跑完整 CI**

```powershell
mvn -B verify
cd ai-module
python -m pytest -q --ignore=tests/test_memory_store.py
cd ..\frontend
npm ci
npm test
npm run build
```

- [ ] **Step 5: 生成并推送候选证据**

```powershell
git log --graph --decorate --oneline --first-parent 747842c^..codex/history-feature-split |
  Set-Content .workflow/evidence/2026-12-04-history-feature-split-graph.txt
git rev-parse codex/history-feature-split^{tree} |
  Set-Content .workflow/evidence/2026-12-04-history-feature-split-tree.txt
git rev-parse origin/main^{tree} |
  Add-Content .workflow/evidence/2026-12-04-history-feature-split-tree.txt
git push -u origin codex/history-feature-split
```

Expected: GitHub 可见候选历史，`main` 仍为 `15857c5`。

---

## 5. Decision Gate：是否替换 GitHub main

**Goal:** 仅当用户单独批准后，用可回滚的 `--force-with-lease` 发布候选历史。

- [ ] **Step 1: 保护旧主干**

```powershell
git tag -a archive/main-before-feature-split-2026-12-04 15857c5 -m "Archive pre-split main history"
git push origin archive/main-before-feature-split-2026-12-04
```

- [ ] **Step 2: 检查远端 main 未被推进**

```powershell
git fetch origin main
$remoteMain = git rev-parse origin/main
if ($remoteMain -ne '15857c5a98d2b0ad2ca63c0b8a000736e731c5b8') {
  throw "origin/main moved; re-run candidate verification"
}
```

- [ ] **Step 3: 用户批准后替换 main**

```powershell
git push --force-with-lease=main:15857c5a98d2b0ad2ca63c0b8a000736e731c5b8 origin codex/history-feature-split:main
```

- [ ] **Step 4: 验证远端树和 Actions**

```powershell
git fetch origin main
$candidateTree = git rev-parse codex/history-feature-split^{tree}
$remoteTree = git rev-parse origin/main^{tree}
if ($candidateTree -ne $remoteTree) { throw "remote tree mismatch" }
gh run list --branch main --limit 5
```

- [ ] **Step 5: 回滚**

```powershell
git fetch origin main
$currentMain = git rev-parse origin/main
git push --force-with-lease=main:$currentMain origin archive/main-before-feature-split-2026-12-04:main
git fetch origin main
git rev-parse origin/main
```

Expected: 回滚后恢复为 `15857c5a98d2b0ad2ca63c0b8a000736e731c5b8`。

---

## 6. Work Package D：GitHub 治理与社区健康

**Goal:** 补齐 PR/Issue 协作规则、License、安全策略、依赖更新和分支保护。

**Files:** 新增 `.github/pull_request_template.md`、`.github/ISSUE_TEMPLATE/task.yml`、`.github/ISSUE_TEMPLATE/bug.yml`、`.github/dependabot.yml`、`.github/workflows/dependency-review.yml`、`SECURITY.md`、`CONTRIBUTING.md`、`LICENSE`；修改 `README.md`。

- [ ] **Step 1: 从新版 main 拉治理分支**

```powershell
git fetch origin --prune
git switch -c codex/chore-github-governance origin/main
```

- [ ] **Step 2: 添加 PR 模板**

```markdown
## 目标

## 分支与基线

- 基线：`origin/main@15857c5`
- 任务分支：
- 依赖分支与合并顺序：无

## 功能范围

- [ ] 一个 PR 只包含一个主题
- [ ] 没有把历史叠超过 1 层

## 验证

- [ ] Java
- [ ] Python
- [ ] Frontend
- [ ] Docs links

## 风险与回滚

## 证据路径
```

- [ ] **Step 3: 添加 Issue 模板**

`task.yml` 包含目标、验收标准、非目标、分支与基线、验证方式、证据路径。`bug.yml` 包含复现步骤、预期行为、实际行为、日志、环境、回归测试。

- [ ] **Step 4: 添加 MIT License、SECURITY 和 CONTRIBUTING**

MIT License 使用 `Copyright (c) 2026 liyuhh985`。`SECURITY.md` 要求安全问题和凭据泄露走私密报告，不在公开 Issue 贴 token。`CONTRIBUTING.md` 记录分支命名、提交格式、测试、证据和 PR 单主题要求。

- [ ] **Step 5: 添加 Dependabot**

```yaml
version: 2
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
  - package-ecosystem: "maven"
    directory: "/"
    schedule:
      interval: "weekly"
  - package-ecosystem: "pip"
    directory: "/ai-module"
    schedule:
      interval: "weekly"
  - package-ecosystem: "npm"
    directory: "/frontend"
    schedule:
      interval: "weekly"
```

- [ ] **Step 6: 添加 dependency review workflow**

```yaml
name: Dependency Review
on:
  pull_request:
permissions:
  contents: read
  pull-requests: write
jobs:
  dependency-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/dependency-review-action@v4
        with:
          fail-on-severity: high
```

- [ ] **Step 7: 提交并创建 PR**

```powershell
git add .github SECURITY.md CONTRIBUTING.md LICENSE README.md
git commit -m "chore: add repository governance and security templates"
git push -u origin codex/chore-github-governance
gh pr create --base main --head codex/chore-github-governance --title "chore: add repository governance" --body "Adds PR/Issue templates, Dependabot, dependency review, security policy, license, and contribution rules."
```

- [ ] **Step 8: 配置 Topics 和仓库说明**

```powershell
gh repo edit liyuhh985/aisafety-platform --description "全栈城市安全隐患智能分析平台：Vue 3 + Spring Boot + FastAPI + LangGraph + RAG + SSE + RabbitMQ" --add-topic spring-boot --add-topic fastapi --add-topic langgraph --add-topic rag --add-topic vue3 --add-topic rabbitmq --add-topic sse --add-topic java21 --add-topic python
```

- [ ] **Step 9: 开启 Dependabot security updates 和安全增强**

在 GitHub 设置中开启 Dependabot security updates、non-provider secret scanning 和 validity checks；把 API 返回保存到 `.workflow/evidence/2026-12-04-github-security-settings.json`。

- [ ] **Step 10: 保护 main**

配置以下规则：

- 要求 PR，至少 1 个 approval。
- 新提交 dismiss stale approval。
- 要求 checks：`Java Unit & Testcontainers IT`、`Python Offline Deterministic Suite`、`Frontend Build & Test`、`Docs Link Check`。
- 要求 conversation resolution。
- 禁止 force push 和 branch deletion。
- 不要求 linear history；功能拆分历史使用 merge commits。

把 protection API JSON 保存到 `.workflow/evidence/2026-12-04-main-branch-protection.json`。

---

## 7. Work Package E：CI、依赖和本地开发可复现

**Goal:** 一次检查覆盖 Java、Python、Frontend 和 Docs，避免重复执行并固定工具链版本。

**Files:** 修改 `.github/workflows/ci.yml`；新增 `.github/workflows/docs-ci.yml`、`.mvn/wrapper/maven-wrapper.properties`、`mvnw`、`mvnw.cmd`、`ai-module/requirements-dev.txt`、`ai-module/requirements.lock`、`ai-module/.python-version`、`frontend/.nvmrc`、`scripts/check-docs-links.mjs`。

- [ ] **Step 1: 从新版 main 拉 CI 分支**

```powershell
git fetch origin --prune
git switch -c codex/chore-ci-reproducibility origin/main
```

- [ ] **Step 2: 固定 Java 和前端执行方式**

添加 Maven Wrapper：

```powershell
mvn -N wrapper:wrapper -Dmaven=3.9.9
```

CI 中原有的 `mvn -B test` 和 `mvn -B verify` 合并为一次：

```powershell
./mvnw -B verify
```

- [ ] **Step 3: 拆分 Python 运行与开发依赖**

`ai-module/requirements-dev.txt`：

```text
-r requirements.txt
python-dotenv
json-repair
pytest
httpx
pip-tools
```

生成锁文件：

```powershell
cd ai-module
python -m pip install pip-tools
python -m piptools compile --generate-hashes --output-file requirements.lock requirements-dev.txt
```

- [ ] **Step 4: 添加 frontend job**

使用 `actions/setup-node@v4`、Node `22`、npm cache，执行：

```powershell
npm ci
npm test
npm run build
```

- [ ] **Step 5: 添加 docs link check**

`scripts/check-docs-links.mjs` 扫描 `README.md`、`docs/README.md`、`docs/current/README.md` 和 `docs/current/` 下全部 Markdown，拒绝缺失的相对链接，并输出来源文件与目标路径。

- [ ] **Step 6: 收紧 workflow 权限与并发**

主 workflow 顶部加入：

```yaml
permissions:
  contents: read
concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

Java、Python、Frontend、Docs job 分别设置 `30`、`15`、`10`、`5` 分钟 timeout。

- [ ] **Step 7: 验证完整检查**

```powershell
./mvnw -B verify
cd ai-module
python -m pytest -q --ignore=tests/test_memory_store.py
pip check
cd ..\frontend
npm ci
npm test
npm run build
cd ..
node scripts/check-docs-links.mjs
```

- [ ] **Step 8: 提交并创建 PR**

```powershell
git add .github .mvn mvnw mvnw.cmd ai-module/requirements-dev.txt ai-module/requirements.lock ai-module/.python-version frontend/.nvmrc scripts/check-docs-links.mjs
git commit -m "chore: make Java Python frontend and docs checks reproducible"
git push -u origin codex/chore-ci-reproducibility
gh pr create --base main --head codex/chore-ci-reproducibility --title "chore: make CI reproducible" --body "Adds frontend and docs CI, Maven Wrapper, Python lock/dev requirements, Node/Python version pins, workflow permissions, concurrency and timeouts."
```

---

## 8. Work Package F：README 与现行文档修复

**Goal:** 让主页只引用真实存在且仍为 current 的文档，移除过期“无 CI/CD”表述。

**Files:** 修改 `README.md`、`docs/README.md`、`docs/current/README.md`；新增 `docs/current/repository-operations.md`、`docs/current/feature-history.md`。

- [ ] **Step 1: 从新版 main 拉文档分支**

```powershell
git fetch origin --prune
git switch -c codex/docs-current-truth origin/main
```

- [ ] **Step 2: 修复 README 的 4 个失效链接**

将已不存在的 architecture、SSE、MQ 和 lifecycle 链接映射到：

- `docs/current/project-overview.md`
- `docs/current/api-streaming-and-frontend.md`
- `docs/current/reliability-and-consistency.md`
- `docs/current/security-files-lifecycle.md`

- [ ] **Step 3: 修正已知边界**

把 `当前未包含 CI/CD 工作流，部署采用文档化 Runbook。` 改为：CI 覆盖 Java、Python、Frontend 和 Docs，部署仍为文档化手动流程。

- [ ] **Step 4: 增加 repository-operations.md**

记录分支命名、基线选择、PR 大小上限、分支保护、archive tag、release 流程和工作树删除检查。

- [ ] **Step 5: 增加 feature-history.md**

记录 PR #14 原始提交范围和重建后的功能 merge 图。历史替换前标注旧链为当前事实；替换并经用户批准后，把新功能分离历史标为权威。

- [ ] **Step 6: 添加 README badges**

只添加 CI、release 和 license badge；对应 workflow、release、license 不存在时不加空 badge。

- [ ] **Step 7: 验证**

```powershell
node scripts/check-docs-links.mjs
git diff --check
```

- [ ] **Step 8: 提交并创建 PR**

```powershell
git add README.md docs/README.md docs/current/README.md docs/current/repository-operations.md docs/current/feature-history.md
git commit -m "docs: restore current repository truth and feature map"
git push -u origin codex/docs-current-truth
gh pr create --base main --head codex/docs-current-truth --title "docs: restore current repository truth" --body "Fixes README dead links, removes stale CI statement, and adds repository operations and feature history docs."
```

---

## 9. Work Package G：首次发布与最终审计

**Goal:** 打第一个可追溯 release，清理剩余 refs，并证明仓库进入稳定状态。

- [ ] **Step 1: 确认 main 全绿**

```powershell
git fetch origin --prune
gh run list --branch main --limit 10
```

Expected: Java、Python、Frontend、Docs 和 Dependency Review 均 success。

- [ ] **Step 2: 创建 annotated release tag**

```powershell
git fetch origin main
git tag -a v0.1.0 origin/main -m "v0.1.0: full-stack safety platform baseline"
git push origin v0.1.0
gh release create v0.1.0 --title "v0.1.0" --generate-notes
```

- [ ] **Step 3: 执行最终审计**

```powershell
git branch -a -vv
git worktree list
git tag -n
gh repo view liyuhh985/aisafety-platform --json repositoryTopics,description,defaultBranchRef,visibility
gh api repos/liyuhh985/aisafety-platform/community/profile
gh api repos/liyuhh985/aisafety-platform/branches/main/protection
```

Expected: 无长期 feature branch；无遗留 worktree；main 受保护；community profile 有 README、LICENSE、SECURITY、CONTRIBUTING、Issue template、PR template；release `v0.1.0` 存在。

- [ ] **Step 4: 写最终证据**

写 `.workflow/evidence/2026-12-04-final-repository-audit.md`，记录分支数、工作树、tag、分支保护、release URL、仍存风险。

- [ ] **Step 5: 更新项目状态**

更新 `.workflow/project-status.md`，记录当前 main tree、release tag、下一维护动作和阻塞状态。

---

## 10. Cross-Repository Task：为 personal-workflow 建远端

**Goal:** 让个人工作流仓库也使用 `origin/main`，移除长期“无远端例外”。

- [ ] **Step 1: 创建 private GitHub repository**

```powershell
cd E:\MyProjects\personal-workflow
gh repo create liyuhh985/personal-workflow --private --source . --remote origin --push
```

- [ ] **Step 2: 保护 main**

要求 PR、`npm test`、`npm run validate`，禁止 force push 和删除。

- [ ] **Step 3: 更新工作流状态**

远端建立后，在任务契约中记录工作流仓库的 `origin/main` commit，不再使用“无远端”例外。

---

## 11. 总验收矩阵

| 项目 | 通过条件 | 证据 |
|---|---|---|
| 工作区安全 | 29 项内容进入 `codex/docs-workflow-sync`，没有覆盖或丢弃 | PR URL、`git status` |
| 分支清理 | 已合并 feature 删除；4 条未合并线由 archive tag 保留 | `git branch -a -vv`、`git ls-remote --tags` |
| 工作树清理 | 只剩主工作树和当前活动任务 worktree | `git worktree list` |
| 历史拆分 | 候选分支有 9 个功能 merge，tree hash 等于 `15857c5^{tree}` | tree hash 文件、feature-split graph |
| 历史发布 | 替换前有 `archive/main-before-feature-split-2026-12-04` tag | tag commit、PR URL |
| GitHub 治理 | License、SECURITY、CONTRIBUTING、PR/Issue template、Dependabot 存在 | community profile API |
| 分支保护 | 禁止 force push 和删除，要求 PR 与 4 个 checks | branch protection API |
| CI | Java、Python、Frontend、Docs、Dependency Review 全绿 | Actions run URL |
| 文档 | README 无 broken links，不再声称无 CI/CD | docs link check 输出 |
| 发布 | `v0.1.0` tag 和 release 存在 | GitHub release URL |
| 个人工作流 | private remote 建立并保护 main | workflow repo URL 与 protection API |

---

## 12. 停止条件与回滚

### 立即停止

- 复制 29 项未提交内容时出现路径缺失或内容冲突。
- archive tag 未成功推送到远端。
- 任一 worktree 的绝对路径不在允许目录内。
- 影子分支 tree hash 与 `15857c5^{tree}` 不同。
- Java、Python、Frontend、Docs 或 Dependency Review 任一检查失败。
- Secrets 扫描命中真实 token、私钥、生产地址或凭据。
- `origin/main` 在校验后被其他提交推进。

### 历史替换回滚

```powershell
git fetch origin main
$currentMain = git rev-parse origin/main
git push --force-with-lease=main:$currentMain origin archive/main-before-feature-split-2026-12-04:main
git fetch origin main
git rev-parse origin/main
```

Expected: `origin/main` 回到 `15857c5a98d2b0ad2ca63c0b8a000736e731c5b8`。

### 分支与工作树回滚

- 已合并分支无需回滚，其提交在 `main` ancestor 中。
- 未合并线通过 `git switch -c codex/<topic>-restored archive/<topic>-2026-12-04` 恢复。
- 工作树通过 `git worktree add --detach E:\java\newProject-worktrees\restored archive/address-flow-plan-2026-12-04` 恢复。
- 不通过重新创建同名分支的方式覆盖 archive tag。

---

## 13. 明确不做

- 不重写业务代码来迎合历史拆分。
- 不删除未合并实验后再凭记忆重写。
- 不在同一次提交中混合分支清理、CI、README 和业务功能。
- 不把当前证据截图迁移到 Git LFS；仓库体积暂不构成问题。
- 不添加没有维护者的 CODEOWNERS。
- 不启用会自动修改 main 的 auto-merge 或 auto-release。
- 不把个人面试台账、`.agents/` 技能副本和本机绝对路径继续扩散到公开仓库。

---

## 14. 建议执行顺序摘要

```text
A 保护 29 项未提交内容
  |
B 归档 4 条未合并线 + 清理 19 条已合并分支 + 6 个工作树
  |
C 影子重建 9 个功能 merge + tree hash + 全量 CI
  |
Decision Gate：用户批准后 force-with-lease 替换 main
  |
D GitHub 治理 + 分支保护
  |
E CI 可复现 + 前端/文档检查
  |
F README 与 current 文档修复
  |
G v0.1.0 release + 最终审计
```

**推荐下一步：** 先执行 Work Package A。它是解除“脏工作区停在旧分支”风险的低风险前置动作，也是后续所有清理与历史重建的入口。
