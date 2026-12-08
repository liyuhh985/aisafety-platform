# 前端刷新优化与请求统一完成报告

## 完成情况

- 目标：修复 `HomeView.vue` 在 `<keep-alive>` 下的登录态不刷新根因并恢复 SPA 跳转；统一收敛全仓 28 处业务 API 裸 `fetch` 至 `utils/request.js`，确保 HTTP 401 与业务 `code === 401` 统一弹出重新登录提示。
- 改动：
  - `frontend/src/utils/request.js`：导出 `authorizedFetch`（自动注入 Bearer Token、支持 `skipAuth`、HTTP 401 统一触发 `notifyAuthExpired()`），`request()` 底层复用并对 JSON `code === 401` 触发过期提示并抛出 `ApiError`。
  - `frontend/src/views/HomeView.vue`：抽离 `syncAuthState()`，在 `onMounted`、`onActivated` 与 `window` `storage` 事件中同步登录态、角色与昵称，并在切换账号或退出时中止对话/轮询、清理内存态；将 `/api/ai/session` 与 `/api/ai/assistant/stream` 迁入 `request` / `authorizedFetch`。
  - `frontend/src/views/LoginView.vue`：改用站内安全路径校验与 `router.replace(safeRedirect)`，不再依赖整页刷新。
  - `frontend/src/components/AddressPicker.vue`、`SecureImage.vue`、`frontend/src/views/AnalysisView.vue`、`HazardDetailView.vue`、`HazardListView.vue`、`HistoryView.vue`、`MapPage.vue`、`ReportDetailView.vue`：全面迁移至 `request` / `authorizedFetch`，移除各自私自清除 token 或硬跳 `/login` 逻辑。
  - `frontend/tests/requestAuth.test.mjs`、`frontend/tests/homeKeepAliveSync.test.mjs`、`frontend/tests/authExpiryWiring.test.mjs`：新增并更新单元测试与裸 `fetch` 扫描防回退守卫。
- 完成时间：2026-12-08

## 分支与工作树

- 基线：`origin/main@d164ecb4e5ab198d46eb8053a6cae8a89522862f`
- 任务分支：`codex/fix-frontend-refresh-and-fetch`
- 合并 commit / PR：待建 PR 并合入 `main`
- 本地分支：保留（待 PR 合并后删除）
- 远端分支：保留（待 PR 合并后删除）
- 工作树：`e:/java/newProject`

## 验证证据

- 命令：`npm --prefix frontend test`
- 退出码：0
- 结论：29 项单元测试全部通过（0 失败，耗时 384.94ms），含新增 `authorizedFetch` / 业务 `code === 401`、`HomeView` `onActivated` 激活态刷新、全仓业务裸 `fetch` 清零校验及既有 5 个 Vue 消费组件编译。
- 命令：`npm --prefix frontend run build`
- 退出码：0
- 结论：Vite 8.4.1 生产打包 70 个模块成功，耗时 454ms。
- 证据路径：`.workflow/evidence/2026-12-08-frontend-refresh-and-fetch-report.md`

## 审查结论

- 审查方式：只读验证子代理审查 `codex/fix-frontend-refresh-and-fetch` 改动范围、契约对齐与测试证据。
- 发现的问题：`HazardDetailView.vue` 的 `handleWithdraw()` 在 `catch` 分支未区分 `err.status === 401`，可能先弹网络异常提示。
- 已修复的问题：已在 `HazardDetailView.vue` 的 `handleWithdraw()` 补充 `err.status === 401` 分支并重跑全量测试与生产构建通过。
- 剩余风险：本地无运行中的后端实例，`onActivated` 与 401 弹窗的真实端到端行为依赖单元/静态校验及后续部署/预览回归。

## 未完成或后续

- 下一步：按独立分支契约推进地图页 P0/P1 核心问题优化（`MapPage.vue` 首次加载点位不显示、手机端抽屉定位、状态 3 颜色与文案统一、筛选视角保留及缺坐标处理）。

## 停止条件检查

- [x] 验收标准全部有证据。
- [x] 没有范围外改动。
- [x] 项目状态已更新。
- [ ] 任务分支和工作树已按规则清理，或记录了保留原因。（将在 PR 合并后执行清理）
- [ ] 基线和合并 commit/PR 已记录。（将在 PR 合并后补齐或随合并记录）
- [x] 下一步动作已记录。
