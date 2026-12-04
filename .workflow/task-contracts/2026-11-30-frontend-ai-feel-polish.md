# 前端去“AI 感”视觉优化任务契约

- 日期：2026-11-30
- 状态：已批准并执行（用户指示：“先全面优化一遍，我先离开”）
- 源码：`E:\java\newProject\.frontend-latest\`（来自 `codex/address-flow-plan` 的 `frontend/`，基线提交 `8dd3445`）
- 旧副本 `.frontend-work/`、`.frontend-sync-dist/`、`.codex-remote-frontend-edit/` 不修改。

## 目标

在不增删功能、不改交互逻辑、风格相近的前提下，去除界面的“AI 感”视觉特征：毛玻璃、大面积渐变、发光阴影、装饰性 emoji、持续动画装饰，并统一按钮、卡片、弹窗、提示等基础界面的样式。

## 验收标准

- [ ] `npx vite build` 退出码 0。
- [ ] `node --test` 运行 `tests/` 下全部 `*.test.mjs`，全部通过（基线 22/22）。
- [ ] `tests/compileHazardTaxonomyConsumers.mjs` 退出码 0。
- [ ] 全局样式去除 `backdrop-filter`、`glass` 类与 `animate-bounce` 装饰；页面背景改为纯色或极弱渐变。
- [ ] 装饰性 emoji（⚡、✨、💡、✅、⚠️ 等 UI 装饰）替换为统一的内联 SVG 线性图标或去除；功能性文字含义保持不变。
- [ ] 按钮统一为少量变体（主要、次要、危险、文字），hover/focus/disabled 状态可见。
- [ ] 所有修改在 `.frontend-latest/src` 内完成，并可由 `git diff --no-index` 对基线复核。

## 本次不做什么

- 不增删页面、按钮、字段或业务流程。
- 不修改路由、API 调用、请求参数、SSE 事件处理、`interrupt` 回传、`request_id` 规则、建单状态判定。
- 不修改 `tests/`、`vite.config.js`、`package.json` 来让检查通过。
- 不修改后端代码，不修改主仓库中已有的未提交改动。

## 约束

- 不修改无关代码；超出契约的改动先记录到 `.workflow/project-status.md`，不擅自扩大范围。
- 新增文件仅限于图标组件或样式辅助文件，需在完成报告中列出。
- 同一验证连续修复三轮仍失败时停止，并等待用户决策。

## 停止条件

- 验收标准全部有证据，或确认某项无法验证并已注明原因。
- 完成报告写入 `.workflow/evidence/`，项目状态已更新。
- 出现范围外改动或需要业务判断时停止，等待用户确认。

## 验证方式

- 命令：`npx vite build`，预期退出码 0。
- 命令：`node --test tests/*.test.mjs`，预期 22/22 通过。
- 命令：`node tests/compileHazardTaxonomyConsumers.mjs`，预期退出码 0。
- 命令：`git diff --no-index --stat <基线目录> .frontend-latest`，列出改动范围。
- 证据路径：`.workflow/evidence/2026-11-30-frontend-polish-*.md`
