# 地图页核心缺陷与交互优化任务契约

- 日期：2026-12-08
- 状态：已完成

## 目标

修复 [`MapPage.vue`](../../frontend/src/views/MapPage.vue) 在前端分析报告中发现的 P0/P1 核心问题与高优先级体验瑕疵：首次加载点位不显示、手机端抽屉溢出视口、状态 3 颜色/文案三端不一致、筛选强制重置视角、缺失坐标静默兜底市中心假位置以及错误图标残余 emoji。

## 分支与基线

- 基线：`origin/main@fe189e1654d21771142579faf5dd72d540d6df55`
- 任务分支：`codex/fix-map-rendering-and-mobile-ui`
- 工作树：`e:/java/newProject`
- 依赖分支与合并顺序：无（基于已合并 PR #60 的最新 `origin/main`）
- 合并后清理：PR 合并后删除本地分支 `codex/fix-map-rendering-and-mobile-ui` 与对应远端分支

## 验收标准

- [x] **P0 首次加载点位立即可见**：`loadDataAndInit()` 创建 `mapInstance` 后立即渲染初始点位并自适应视野（`renderMarkers({ fitView: true })`），`complete` 事件仅作补充兜底且不重复创建 Marker。
- [x] **P1 手机端抽屉不溢出视口**：`.map-page` 使用 `100dvh`（兜底 `100vh`），`<=767px` 下 `.panel-toggle-capsule` 与 `.hazard-drawer` 采用 `position: fixed` 避让底栏并限制 `max-height`，保证 `390×844` 视口内完整展示。
- [x] **P1 五态图例与点位、抽屉、信息窗统一**：通过 `frontend/src/utils/mapHazards.js` 统一状态映射，状态 3 在筛选芯片、地图 Marker、抽屉徽章与信息窗均统一为绿色 `#16a34a` 与 `'待验收/已办结'`。
- [x] **P1 筛选保留当前视角**：状态筛选、分类筛选与重置筛选条件只重绘点位（`fitView: false`），不强行调用 `setFitView` 破坏用户缩放与平移；提供显式“全览”按钮主动聚焦当前可见点位。
- [x] **P1 缺失坐标不再假兜底**：严格校验 `longitude`/`latitude` 有效性，缺失或非法坐标工单不在地图渲染假市中心点位，抽屉中标明“暂无定位坐标”并禁用“定位”按钮；返回达到 100 条上限时给出提示。
- [x] **P2 细节完善**：错误遮罩 `⚠️` 替换为 SVG 警告图标；地图 Marker 支持随 `activeId` 选中高亮联动。
- [x] 新增地图单测与原有前端全量测试、SFC 编译及生产构建全部通过。

## 本次不做什么

- 不移除 `VITE_AMAP_KEY` 环境变量兜底常量，避免无 `.env` 的本地/云端构建报错白屏。
- 不修改后端 `/api/hazard/map` 接口（不改 `limit=100` 服务端策略，不引入聚合插件大改）。
- 不改造全站其它页面的设计令牌与 emoji。

## 约束

- 只修改 `frontend/` 及必要的 `.workflow/` 文档与证据文件，不修改后端与构建配置。
- 不得修改已有测试放宽断言。

## 停止条件

- 验收标准全部有测试与构建证据。
- 验证命令全部通过，且无范围外改动。
- 同一验证连续三轮失败时停止并请用户决策。

## 验证方式

- 命令：`npm --prefix frontend test`
- 命令：`npm --prefix frontend run build`
- 证据路径：`.workflow/evidence/2026-12-08-map-optimization-report.md`
