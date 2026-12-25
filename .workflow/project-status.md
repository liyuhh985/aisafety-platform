# 项目状态

- 当前目标：准备 Java 后端开发 / AI 应用开发实习面试，同时维护项目真实技术证据。
- 更新时间：2026-12-12

## 已完成

- 全链路 TraceId、失败回执恢复、Python 线程池上下文和 SSE Micrometer 指标已提交。
- 提交：`e48168a16019b0fbe33a98d7fa54f83306a50efa`
- Java 188 项测试、Trace/MQ 定向 Python 测试和真实 RabbitMQ Header 往返已有证据。
- 面试每日计划已补充四周主线轮换、每日算法和独立技术进阶轨。
- Personal AI Workflow 已接入项目：学习模式、面试学习模式、台账、Skills、项目状态与决定记录均已建立。
- LeetCode 200 岛屿数量代码验收通过；已记录复杂度和递归栈风险。
- 2026-12-01 主线完成：Outbox 复测 75、Spring 部分掌握 82；LeetCode 33 代码验收通过。
- 次日只复测受检异常 rollbackFor 与清理任务对账状态映射。
- GitHub Actions 双栈 CI 与 Testcontainers（MySQL 8 / RabbitMQ 3.13 / Redis 7）集成测试套件（F1～F4）已提交推送（`51cf3f3` / `1fde750` / `281f292`），并在 GitHub Actions Run `#46585157668` 双作业全绿通过（`python-ci`: `1110 passed, 3 skipped, 6 subtests passed`；`java-ci`: `188` 单测 + `4` 项真容器 `*IT` 全通过，`BUILD SUCCESS`；报告：`.workflow/evidence/2026-12-01-ci-testcontainers-report.md`）。
- 2026-12-02 ai-module 供应商/端点级轻量熔断与 Failover 已完成，分支 `codex/provider-resilience`，提交 `15cb964` / `f9dfe0d` / `3b519aa`；全量 `1158 passed, 3 skipped, 6 subtests passed`，最终只读审查为 Ready（报告：`.workflow/evidence/2026-12-01-provider-resilience-report.md`）。
- 2026-12-02 AI 建单 requestId 唯一冲突回查边界已修复：`createAi` 通过独立 `HazardRequestIdLookup` 的 `REQUIRES_NEW` 事务读取已提交记录；分支 `codex/hazard-create-ai-idempotency`，提交 `92009a4` / `d4c4b84` / `f639da0` / `a769d9d` / `1c94e2f` / `97a16cd`；GitHub Actions Run `46908098110` 与收尾文档 Runs `46909364577` / `46910444858` 均双作业全绿（Java 188 单测 + 9 项真容器 IT，Python `1158 passed, 3 skipped, 6 subtests passed`；报告：`.workflow/evidence/2026-12-02-hazard-create-ai-request-id-lookup-report.md`）。
- 2026-12-04 BM25 关键词检索已通过 PR #14 合入 `main`（merge commit `5e056a59200205b2fd670b473944aee665e50bcf`）：只 cherry-pick 来源提交 `d81c9ad`，并新增依赖导入期降级提交 `eb8be2a`；PR 检查与 `main` 合并后 Run `47281382181` 双作业全绿。集成分支最终提交 `6e2e145`；Python 全量回归 `1190 passed, 3 skipped, 6 subtests passed`，Java 单测 + 12 项真容器 IT 全过，前端 `23` 项测试和构建通过。完成报告：`.workflow/evidence/2026-12-04-bm25-mainline-integration-report.md`。
- 2026-12-02 P2 模型推理核心认知（Prefill/Decode、KV Cache、TTFT/TPOT、PagedAttention、量化）验收 86 分，状态 `已掌握`，下次复习 `2026-12-06`；不写成做过 vLLM 部署或源码实践。
- 2026-12-03 主线完成：三道旧题复测通过；RAG/Agent 项目串联 83；LeetCode 46 回溯验收通过。
- 2026-12-03 锁/事务边界修复完成：`HazardServiceImpl.create/createAi` 使用 Redisson Watchdog，并用独立 `REQUIRES_NEW` 事务执行建单；分支 `codex/hazard-lock-transaction-boundary` 最终 `2f9bfb4`，本地 `192` 单测通过，GitHub Actions Run `#47140569146` 为 `192` Java 单测 + `12` 真容器 IT + Python `1158 passed` 全绿；完成报告：`.workflow/evidence/2026-12-03-hazard-lock-transaction-boundary-report.md`。
- 2026-12-04 周五完整模拟完成：综合 84；自我介绍 82、项目 78、技术 82、AI/RAG 82、LeetCode 56 95。四个弱项留待 12-05 短复测。
- 2026-12-04 仓库清理完成：4 条未合并线已推送 archive tag 并删除活动分支；19 条已合并本地 feature 和全部远端 feature 已删除；10 个工作树缩减到 2 个；原主工作树 29 项内容已备份并切回最新 main。证据：`.workflow/evidence/2026-12-04-branch-cleanup.md`。
- 2026-12-04 功能分离历史完成：PR #14 的 35 个 commit 重建为 12 个独立功能/文档 merge，候选 tree 与旧 main 完全一致；旧 main 保存在 `archive/main-before-feature-split-2026-12-04`，main CI Run `47322986435` 全绿。
- 2026-12-04 GitHub 治理完成：MIT License、SECURITY、CONTRIBUTING、CODE_OF_CONDUCT、PR/Issue 模板、Dependabot、Topics 和 main protection 已配置。Community health 从 28% 提升到 85%。
- 2026-12-04 安全告警清零：前端 6 个安全告警已通过 lockfile 修复；Dependabot open alerts 为 0。
- 2026-12-04 CI 可复现完成：Maven Wrapper 3.9.9、Python 3.11 lock、Node 22、Frontend Build & Test、Docs Link Check、workflow 权限/并发/timeout 已落地；PR #46 四项 checks 全绿。
- 2026-12-04 首次发布完成：`v0.1.0` annotated tag 和 GitHub Release 已创建，tag 指向 `8178a7e`；release URL：https://github.com/liyuhh985/aisafety-platform/releases/tag/v0.1.0。发布后 main 追加最终审计和 Testcontainers f2 稳定性修复，last audited main 为 `7d62f94`; 后续 docs-only merge 可能继续推进 main。
- 2026-12-04 Testcontainers f2 稳定性修复已合入：测试前等待 Rabbit listener 与 queue consumer ready；PR #56 连续 Java CI 通过。最终 Community health 100%，open PR 0，Dependabot alerts 0；last audited main CI Run `47346531852` 全绿。

## 正在处理

- 无。仓库一次性优化 A-G 已完成并发布 `v0.1.0`。

## 阻塞

- 无。

## 待验证

- 下一次全新会话能否只凭工作流台账恢复学习状态，并避免无理由重复旧主题。
- 2026-12-04 周五模拟集中完成 `TraceId`、`Testcontainers/CI`、`Provider Resilience`、`P2 模型推理认知` 与 `2A 锁/事务修复` 的 90 秒脱稿串联。
- BM25 集成后因本机 MySQL 不可用未重跑检索指标；历史评估保留但不得冒充为本次复测。`_lifespan` 预热 warning 尚无自动化断言。
- （范围外新发现待办）`FileAssetService.register(...)` 未对实体设置 `visibility` 默认值，在无列默认值的 `tb_file_asset`（`NOT NULL`）上直接调用会触发 SQL 约束异常；需另开契约评估补充默认 `VISIBILITY_AUTHENTICATED`。
- Testcontainers `HazardCreateFaultInjectionIT.f2` 曾出现一次 MQ 时序波动；同提交另一条 Java run 和失败 job 重跑均通过，后续继续观察稳定性。

## 下一步

- 维护 `v0.1.0`；后续任务从 `origin/main` 拉分支，合并后删除分支和工作树。
- MIMO 额度恢复后，用一条受控请求验证 OpenDesign → MIMO 真实 Failover；在此之前不消耗真实额度。
- BM25 已合入 `main`；后续仅在数据库可用时补跑真实检索评估，并观察索引 TTL、预热告警和运行指标。
- 学习 `2B`（Prompt Injection 多层防线 + RAG 忠实度 Faithfulness 评测框架，可补进 Lab）并扩展 `tb_resource_cleanup_outbox` 的 F4 用例。
- 单独评估 `FileAssetService.visibility` 默认值和 `HazardCreateFaultInjectionIT.f2` 稳定性。

## 前端去“AI 感”优化（2026-11-30）

- 契约：`.workflow/task-contracts/2026-11-30-frontend-ai-feel-polish.md`（已批准）
- 完成报告：`.workflow/evidence/2026-11-30-frontend-polish-report.md`
- 源码：`.frontend-latest/`（基线 `codex/address-flow-plan` 提交 `8dd3445`）
- 已完成：毛玻璃全部移除、渐变/蓝色发光阴影收敛、按钮与卡片统一、背景动画去除、7 处装饰 emoji 去除。构建、22/22 测试、编译检查通过。
- 未完成：视觉截图对比（预览服务启动被策略拒绝）；语义图标未替换为 SVG；按钮排版逐页检查。
- 下一步：启动预览做截图对比，再替换语义图标。

- 首页问候语改为“今天要处理哪处隐患？”，并在空会话时新增三张输入引导卡片（拍照研判、文字上报、我的工单）。引导只填入输入框，不自动发送；未改发送、SSE、interrupt 逻辑。构建、22/22 测试、编译检查通过。未做截图对比。

- 首页输入引导改为组件 `InputGuideShowcase.vue`：左侧两种图文输入方式（文字描述、图文上报），右侧逐字打出示例、依次显示研判结果的动态演示；示例内容使用本系统真实分类（井盖缺失、消防通道占用）。点击“用这个示例”只填入输入框，不自动发送。减少动效偏好下直接显示完整结果。已删除旧的三张引导卡片及其样式。构建、22/22 测试、SFC 编译通过；未做截图对比。

- 2026-12-01：前端已同步到 Git。分支 `codex/frontend-polish`（基于 `origin/main`），提交 `57c3e53`，已推送到 GitHub。包含地址确认流程、去“AI 感”视觉优化、首页输入引导与地图页修复。证据：`.workflow/evidence/2026-12-01-frontend-sync-report.md`。已通过 PR #13 合并到 `main`（合并提交 `747842c`）。临时工作树与 `.frontend-latest` 已清理。

## 登录过期弹窗验证中发现的新问题（2026-12-08，调查中）

- 任务分支：`codex/fix-login-expiry-prompt`（基线 `origin/main` = `fd40e40`），契约：`.workflow/task-contracts/2026-12-08-login-expiry-prompt.md`
- 已验证通过：过期 token 打开首页会弹出"登录已过期"对话框；"留在当前页"可关闭；无 token 时不弹；24 项测试与构建通过。
- **已更正（非缺陷）**：最初记录"点击导航链接与重新登录后 URL 不跳转"，经排查是测试方式问题——无头浏览器标签页处于后台被节流，`router.push` 与动态 `import` 挂起。用 `Page.bringToFront` 加焦点模拟后，线上旧版本与本地构建都能正常跳转。
  - 复现：注入过期 token → 打开 `/` → `document.querySelector('a[href="/hazard"]').click()` → 连续 5 秒轮询 `location.pathname` 仍为 `/`；点击"重新登录"后连续 4 秒仍为 `/`。
  - 控制台无异常、无报错；仅出现 `[vite] server connection lost. Polling for restart...`（HMR 重连，与路由无关）。
  - 待查方向：路由守卫是否被中断（`beforeEach` 内新增的 `checkAuthExpiry()`）、是否存在其他守卫或重定向、对话框 `router.push` 是否被取消。
- **验证中发现并已修复的真缺陷**：跳转 `/login` 后对话框没有关闭（路由守卫在导航提交前用旧地址判断，又触发一次通知）。已改为守卫按目标路由判断、对话框进入登录页自动收起。

## 前端刷新优化与请求统一（2026-12-08）

- 任务分支：`codex/fix-frontend-refresh-and-fetch`（基线 `origin/main` = `d164ecb`），契约：`.workflow/task-contracts/2026-12-08-frontend-refresh-and-fetch.md`
- 证据：`.workflow/evidence/2026-12-08-frontend-refresh-and-fetch-report.md`
- 已完成：
  - 修复 `HomeView.vue` 在 `<keep-alive include="HomeView">` 下登录态/角色不刷新的根因：通过 `onActivated` 与 `window` `storage` 事件同步账号状态并处理切号/退出清理，`LoginView.vue` 恢复安全 SPA 路由跳转（`router.replace`）。
  - `utils/request.js` 导出 `authorizedFetch`（供 SSE 与受保护图片 Blob 复用），并对 HTTP 401 及 JSON 业务 `code === 401` 统一触发 `notifyAuthExpired()`；全仓 9 个业务视图/组件的 28 处业务 API 裸 `fetch` 已全部迁移收敛，移除各页面私自 401 清除 token 或硬跳 `/login` 逻辑。
  - 前端 `29/29` 单元测试及生产构建通过。
- 下一步：继续执行地图页 P0/P1 核心优化（`MapPage.vue` 首次加载点位不显示、手机抽屉定位、状态 3 颜色/文案统一、筛选视角保留及缺坐标处理）。

## 地图页核心缺陷与交互优化（2026-12-08）

- 任务分支：`codex/fix-map-rendering-and-mobile-ui`（基线 `origin/main` = `fe189e1`），契约：`.workflow/task-contracts/2026-12-08-map-optimization.md`
- 证据：`.workflow/evidence/2026-12-08-map-optimization-report.md`
- 已完成：
  - 修复 `MapPage.vue` P0 首次加载点位不显示（实例创建后立即渲染点位，`complete` 仅作 `fitAllMarkers()` 补充）；
  - 修复 P1 手机端抽屉溢出现象（`100dvh` + `<=767px` 固定底栏避让定位与最大高度约束）；
  - 抽取 `utils/mapHazards.js`，统一状态 3 色彩与文案（`#16a34a` + `待验收/已办结`）于筛选、Marker、抽屉和信息窗；
  - 筛选保留用户当前视野（新增显式“全览”按钮）；严格校验经纬度避免缺失坐标假落点；错误遮罩改用 SVG 并增加选中点位高亮联动。
  - 前端 `31/31` 测试与 Vite 生产构建通过，只读验证子代理审查 Ready。
- 下一步：合并地图优化 PR 后按需同步前端最新打包至云端站点，并视需求另开契约推进全站设计令牌与其余页面 emoji 清理。
## 注册发码安全加固（2026-12-12）

- 任务分支：`codex/fix-auth-mail-abuse`（基线 `origin/main` = `391f5b0`），契约：`.workflow/task-contracts/2026-12-12-auth-mail-abuse.md`
- 证据：`.workflow/evidence/2026-12-12-auth-mail-abuse-report.md`
- 事故：12 月 12 日凌晨发码接口被自动化扫描，538 次命中 `/api/auth/code`，18 次进入发信逻辑；截图退信时间与日志一致。
- 已完成：一次性图形挑战、UUID/独立 attempts Key、邮箱/IP/全局限额、SMTP 基础设施熔断、真实 HTTP 429/503、前端注册页接入、真实 Redis IT。
- 验证：Java 212 项单测全过，前端 33 项测试和 Vite 构建通过；只读审查最终 Ready。
- 已推送 Draft PR #68；CI Run `48984513791` 与 `48984481211` 全绿，包含 Java Testcontainers IT。
- 已完成：PR #68 合并到 `main@2c5ce29`，主分支 CI `48985528521` 全绿；后端与前端的生产发布、健康检查和真实发码冒烟均通过。

## Testcontainers F2 偶发失败稳定化（2026-12-25）

- 任务分支：`codex/fix-f2-spy-stub`（基线 `origin/main` = `9ffd00c`），契约：`.workflow/task-contracts/2026-12-25-f2-spy-stub.md`
- 根因：`HazardCreateFaultInjectionIT` 与同 JVM 的 `@SpringBootTest` 用例共享默认 MQ topology/队列/上下文，且 `@SpyBean` Mockito 状态会在用例间残留，导致 f2 的 `doThrow` 未稳定生效、真实 `createAi` 成功。
- 修复：为该 IT 隔离整组 MQ topology 名称，并在 `@BeforeEach` warm-up 前 `reset(hazardService)`。
- 验证：`./mvnw -B -DskipTests test -pl safety-web -am` 本地编译通过；PR #75 的 PR/push 两条 CI 全绿（Java IT 1m19s / 1m40s）。
- 已完成：PR #75 合并到 `main@64d21db`。
- 证据：`.workflow/evidence/2026-12-25-f2-spy-stub-report.md`

## Outbox Relay 逐条 Claim 收敛（2026-12-25）

- 任务分支：`codex/fix-relay-claim-one`（基线 `origin/main` = `9ffd00c`），契约：`.workflow/task-contracts/2026-12-25-relay-claim-one.md`
- 目标：`RelayWorker.run_once` 去掉批量 `_claim_batch` 及部分命中回退重领，改为逐条 `_claim` 独立条件更新，仅投递本轮实际领取成功的行。
- 证据：`.workflow/evidence/2026-12-25-relay-claim-one-report.md`
- 验证：`test_hazard_create_queue.py` 36 passed；离线全量 1192 passed, 3 skipped, 6 subtests passed；只读审查 Ready。
- PR #74 已创建；同提交 push 事件 CI 全绿，PR 事件 Java job 命中既有 `HazardCreateFaultInjectionIT.f2` MQ 时序偶发失败（Python/Frontend/Docs/GitGuardian 通过）。
- 下一步：确认合并 PR #74（或先单独评估 `f2` 稳定性），合并后删除本地/远端 `codex/fix-relay-claim-one` 并移除临时工作树。
