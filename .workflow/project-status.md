# 项目状态

- 当前目标：准备 Java 后端开发 / AI 应用开发实习面试，同时维护项目真实技术证据。
- 更新时间：2026-12-04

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
- 2026-12-04 BM25 关键词检索已合入集成候选主线：分支 `codex/bm25-mainline-integration`（基于 `2f9bfb4`），只 cherry-pick `d81c9ad`，新增依赖导入期降级提交 `eb8be2a`；GitHub Actions Runs `47277823854` / `47278917943` 双作业全绿（Python `1164 passed, 3 skipped, 6 subtests passed`，Java 单测 + 12 项真容器 IT 全过）；只读复审两轮后 Ready。完成报告：`.workflow/evidence/2026-12-04-bm25-mainline-integration-report.md`。

## 正在处理

- Resilience4j 熔断器技术进阶学习；Python 轻量工程实现已完成，面试口述验收仍待完成。
- `codex/provider-resilience` 已推送；GitHub Actions Run `46882311753` 双栈 CI 全绿。
- `codex/hazard-create-ai-idempotency` 已推送，真实 MySQL 并发 RED/GREEN、双栈 CI 和只读审查均已完成；审查结论 Ready，等待合并决策。
- codex/bm25-mainline-integration 已推送，BM25、Provider Resilience、TraceId 和建单链路已共存并通过 CI；等待最终合并 main 决策。

## 阻塞

- 无。

## 待验证

- 下一次全新会话能否只凭工作流台账恢复学习状态，并避免无理由重复旧主题。
- Testcontainers 与 GitHub Actions 的 90 秒面试口述尚待 2026-12-04 验收。
- Resilience4j/Python 熔断实现已完成，但尚未完成口述验收，不计入已掌握主题。
- （代码走查待办）`HazardServiceImpl.create` 与 `createAi` 的 Redisson 创建锁在方法 `finally` 中释放，早于 `@Transactional` 代理提交事务；同时 `tryLock(3, 10, ...)` 使用固定 10 秒租期，锁可能提前失效。需单独契约评估“提交后释放/续租或移除无效锁”。
- BM25 集成后因本机 MySQL 不可用未重跑检索指标；历史评估保留但不得冒充为本次复测。_lifespan 预热 warning 尚无自动化断言。

## 下一步

- 已完成 `codex/provider-resilience` 推送与双栈 CI；后续按面试/生产节奏推进，不再保留实现尾巴。
- MIMO 额度恢复后，用一条受控请求验证 OpenDesign → MIMO 真实 Failover；在此之前不消耗真实额度。
- 2026-12-01 主线学习：先读取学习台账，复测 Outbox 三个薄弱点，再进入 Spring 事务、AOP、Security、SSE。
- 单开契约评估 Redisson 创建锁释放早于事务提交/固定租期问题，并扩展 `tb_resource_cleanup_outbox` 的 F4 用例。
- `codex/hazard-create-ai-idempotency` 已通过只读审查 Ready，等待合并决策。
- codex/bm25-mainline-integration 已 Ready，可在用户确认后合入 main；合并前如数据库恢复，补跑真实 BM25 检索评估。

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
