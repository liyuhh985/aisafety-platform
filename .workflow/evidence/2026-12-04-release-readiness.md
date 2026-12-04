# v0.1.0 发布就绪证据

- 日期：2026-12-04
- 基线：`origin/main@a8dc3a8`

## 已稳定事项

- main 历史已按功能重建为独立 merge 节点。
- 旧 main 保存为 `archive/main-before-feature-split-2026-12-04`。
- 4 条未合并工作线均保存为远端 archive tag。
- 本地和远端只剩 main；旧工作树已清理。
- main 分支保护已启用：要求 PR、四项 checks、conversation resolution，禁止 force push 和删除。
- GitHub 治理文件、MIT License、SECURITY、CONTRIBUTING、PR/Issue 模板已合入。
- Java Maven Wrapper、Python 3.11 lock、Node 22、Frontend CI、Docs Link Check 已合入。
- 前端 6 个安全告警已通过 lockfile 修复。
- 当前 open PR 为 0。

## 已知边界

- `npm ci` 使用 `--legacy-peer-deps` 来规避当前 npm optional dependency 树校验缺陷。
- Testcontainers `HazardCreateFaultInjectionIT.f2` 曾出现一次 MQ 时序波动；同提交另一条 Java run 通过，失败 job 重跑后通过。
- GitHub Dependency Review 因仓库 Dependency Graph 不可用而暂未启用；Dependabot security updates 已启用。
