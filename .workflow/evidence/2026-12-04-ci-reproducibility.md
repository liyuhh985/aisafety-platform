# CI 与依赖可复现验证证据

- 日期：2026-12-04
- 基线：`origin/main@5ea8602`
- 任务分支：`codex/chore-ci-reproducibility`

## 本地验证

- `cmd /c mvnw.cmd -v`：Maven 3.9.9，Java 21。
- `cmd /c mvnw.cmd -B test`：BUILD SUCCESS，192 项 Java 单测通过。
- `node scripts/check-docs-links.mjs`：18 个 Markdown 文件，链接全部有效。
- YAML 解析：`ci.yml`、`docs-ci.yml`、`dependabot.yml` 全部通过。
- 换行/BOM 检查：Maven Wrapper、requirements lock、workflow 和 Dependabot 配置均为 UTF-8、LF。
- `requirements.lock` 由 `uv pip compile --python-version 3.11` 生成，已修正 Python 3.13 解析出 `numpy==2.5.5` 与 CI 3.11 不兼容的问题。
- 前端使用 `npm ci --legacy-peer-deps` 绕过 npm optional dependency 锁树校验缺陷；本地 23 项测试与 build 通过。

## 预期 GitHub 检查

- `Java Unit & Testcontainers IT`
- `Python Offline Deterministic Suite`
- `Frontend Build & Test`
- `Docs Link Check`
