# CI 与依赖可复现完成报告

## 完成情况

- 目标：统一 CI、固定工具链、减少重复执行并修复文档链接。
- 改动：Maven Wrapper、Python lock、frontend job、docs job、workflow 权限/并发/timeout、Dependabot 分组、README 链接修复。
- 完成时间：2026-12-04

## 验证证据

- 本地 Java 192 单测通过。
- Markdown 18 个文件链接全部有效。
- YAML 和编码检查通过。
- 证据路径：`.workflow/evidence/2026-12-04-ci-reproducibility.md`

## 剩余风险

- `requirements.lock` 在 Python 3.13 环境生成，必须由 Python 3.11 CI 验证。
- 前端依赖安全更新已完成，但依赖 review 仍需等 GitHub Dependency Graph 可用。
