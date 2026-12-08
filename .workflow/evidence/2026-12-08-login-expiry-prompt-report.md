# 登录过期前端弹窗完成报告

- 日期：2026-12-08
- 契约：`.workflow/task-contracts/2026-12-08-login-expiry-prompt.md`
- 分支：`codex/fix-login-expiry-prompt`，基线 `origin/main` = `fd40e4054392451cfa990ada67cc5f351af93f7c`
- 后端改动：无

## 改动内容

新增：
- `frontend/src/utils/authToken.js`：解码 JWT `exp`、判断过期、读取本地 token、过期事件订阅与通知。
- `frontend/src/utils/authExpiryWatcher.js`：页面加载检查、30 秒轮询、启动/停止。
- `frontend/src/components/LoginExpiredDialog.vue`：过期提示对话框（"留在当前页" / "重新登录"）。
- `frontend/tests/authToken.test.mjs`、`frontend/tests/authExpiryWiring.test.mjs`。

修改：
- `frontend/src/App.vue`：挂载对话框，启动与停止过期检查。
- `frontend/src/router/index.js`：导航时按目标路由检查过期。
- `frontend/src/utils/request.js`：401 改为触发对话框，不再清除 token 和硬跳转登录页。
- `frontend/src/views/LoginView.vue`：登录成功后整页跳转，避免缓存组件仍显示未登录态。

## 验收结果

| 验收项 | 结果 |
|---|---|
| 解析 exp 并判断过期，容错无 exp / 格式错误 / 空 token | 通过（单元测试覆盖） |
| 挂载、路由切换、30 秒轮询三种时机 | 通过 |
| 401 触发同一对话框，不再硬跳转 | 通过 |
| 对话框含"重新登录"与"留在当前页" | 通过 |
| 重新登录跳转 `/login?redirect=当前路径` | 通过（实测 `/login?redirect=%2Fhazard`） |
| 登录后整页跳转 | 通过（代码与接线测试） |
| 登录页不弹、无 token 不弹 | 通过 |
| 构建 | 通过 |
| 测试 | 24/24 通过（原有 22 + 新增 2） |
| 实测截图 | `%TEMP%\login-expired-dialog.png` |

实测六个场景：过期 token 首页弹窗、关闭弹窗、导航触发再次检查、重新登录跳转且弹窗收起、无 token 不弹、未过期 token 不弹。

## 过程中发现并处理的问题

1. **跳转到登录页后对话框不关闭（真缺陷，已修）**：路由守卫在导航提交前用浏览器旧地址判断，又触发一次通知。改为守卫按目标路由判断，对话框在进入登录页时自动收起。
2. **"路由不跳转"是测试方式问题（非缺陷，已更正记录）**：无头浏览器标签页处于后台被节流，`router.push` 与动态 `import` 挂起。置前并开启焦点模拟后，线上旧版本与本地构建均正常跳转。项目状态中的原记录已更正。

## 未做

- 后端未改：JWT 固定 24 小时、无刷新接口、无滑动续期。
- 30 处裸 `fetch` 未统一改造；首页、地图、地址选择、图片组件的请求仍无 401 处理（靠全局过期检查兜底）。
- 首页 `keep-alive` 登录态不刷新的根因未修，本次用"登录后整页跳转"规避。