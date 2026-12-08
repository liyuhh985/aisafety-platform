# 前端刷新优化与请求统一任务契约

- 日期：2026-12-08
- 状态：已完成

## 目标

1. 修复 `HomeView.vue` 在 `<keep-alive include="HomeView">` 缓存下登录态/角色/昵称不刷新的根因，并恢复 `LoginView.vue` 无整页刷新路由跳转。
2. 统一改造 `frontend/src/` 下各业务页面与组件的裸 `fetch` 调用，全部接入 `utils/request.js`（普通请求走 `request`，SSE 流与受保护图片 Blob 走导出 helper `authorizedFetch`），统一注入 Token 并统一在 HTTP 401 或业务 `code === 401` 时触发 `notifyAuthExpired()` 弹出重新登录对话框，不再各自清除 token 或硬跳转。

## 分支与基线

- 基线：`origin/main@d164ecb4e5ab198d46eb8053a6cae8a89522862f`
- 任务分支：`codex/fix-frontend-refresh-and-fetch`
- 工作树：`e:/java/newProject`
- 依赖分支与合并顺序：无（基于已合并 PR #59 的最新 `origin/main`）
- 合并后清理：PR 合并后删除本地分支 `codex/fix-frontend-refresh-and-fetch` 与对应远端分支

## 验收标准

- [x] `HomeView.vue` 在 `onActivated` 与 `storage` 事件中同步 `isLoggedIn`、`nickname`、`userRole`，且账号变更或退出后能正确复位界面状态并恢复/清理异步建单轮询；`LoginView.vue` 改用 `router.replace(redirect)` 后，从 `/login` 跳回 `/` 无需整页刷新即可更新首页登录态。
- [x] `utils/request.js` 导出 `authorizedFetch`，并对 HTTP 401 与 JSON 业务 `code === 401` 统一触发 `notifyAuthExpired()`。
- [x] `HazardListView.vue`、`HazardDetailView.vue`、`AnalysisView.vue`、`HistoryView.vue`、`ReportDetailView.vue`、`HomeView.vue`（`/api/ai/session`、`/api/ai/assistant/stream`）、`AddressPicker.vue`、`SecureImage.vue`、`MapPage.vue` 全部不再各自裸调业务 `fetch` 或各自硬跳转 `/login`。
- [x] 新增及更新单元测试覆盖 `authorizedFetch`、业务 `code === 401`、`HomeView` 激活态刷新及全仓裸业务 `fetch` 清零校验，全量 `npm test` 与 `npm run build` 通过。

## 本次不做什么

- 不改后端 JWT 过期策略、刷新接口或滑动续期。
- 不在本分支顺手修改 `MapPage.vue` 的点位首次渲染、手机端抽屉或样式问题（地图优化另开独立分支契约）。
- 不调整首页整体视觉样式与非登录态相关的业务逻辑。

## 约束

- 只修改 `frontend/` 及必要的 `.workflow/` 文档与证据文件，不修改后端与构建配置。
- 不降低原有测试标准；仅当目标明确以 `HomeView` `onActivated` 根因修复替代整页跳转规避时，同步更新对应断言并补充更严格的根因测试。

## 停止条件

- 验收标准全部有测试和构建证据。
- 验证命令全部通过，且无范围外改动。
- 同一验证连续三轮失败时停止并请用户决策。

## 验证方式

- 命令：`npm --prefix frontend test`
- 命令：`npm --prefix frontend run build`
- 静态检查：`frontend/src` 下除 `utils/request.js` 与非后端资源读取外，业务 API 裸 `fetch` 为 0。
- 证据路径：`.workflow/evidence/2026-12-08-frontend-refresh-and-fetch-report.md`
