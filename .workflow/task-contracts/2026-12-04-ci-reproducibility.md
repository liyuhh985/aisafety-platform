# CI 与依赖可复现任务契约

- 日期：2026-12-04
- 状态：已完成
- 基线：`origin/main@5ea8602`
- 任务分支：`codex/chore-ci-reproducibility`
- 工作树：`E:\java\newProject`
- 合并后清理：删除本地分支、删除远端分支

## 目标

把 Java、Python、Frontend 和 Docs 检查统一到可复现 CI，减少重复执行，固定工具链，并修复 README 失效链接。

## 验收标准

- [x] Java 使用 Maven Wrapper，只执行一次 `verify`。
- [x] Python 使用 `requirements.lock` 和 `pip check`。
- [x] 新增 frontend CI job。
- [x] 新增 docs link check workflow。
- [x] workflow 增加最小权限、并发取消和 timeout。
- [x] 固定 Python 3.11 与 Node 22。
- [x] README 相对链接全部有效。
- [x] Dependabot 改为分组 minor/patch 并忽略 major。

## 本次不做什么

- 不升级 Spring Boot、Redisson、Vue Router 等 major 版本。
- 不修改业务逻辑。

## 约束

- 不通过跳过失败检查来获得绿色 CI。
- 不把本地绝对路径或凭据写入仓库。

## 停止条件

- 本地 Java 单测通过。
- Markdown、YAML 和换行检查通过。
- GitHub Actions 的 Java、Python、Frontend、Docs 全绿。

## 验证方式

- 命令：`mvnw -B test`
- 命令：`node scripts/check-docs-links.mjs`
- 命令：YAML 与 UTF-8/LF 检查
- 证据路径：`.workflow/evidence/2026-12-04-ci-reproducibility.md`
