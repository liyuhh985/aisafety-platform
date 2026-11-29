# Address Confirmation and Online Smoke Evidence

> 状态：current
> 最终更新：2026-11-28 22:54（真实 OpenDesign 与 Java/MQ 已跑通）
> 日期：2026-11-28
> 范围：地址追问、地址搜索降级、选点确认与建单提交载荷

## 1. 自动化回归

- Python：`1137 passed, 3 skipped, 6 subtests passed`
- 前端：`22 passed`
- 前端 `npm run build`：通过
- Java：`mvn test`：通过
- 后端地址搜索接口：Java 实测 `GET /api/ai/address/search` 返回 200，命中 8 条候选

## 2. 历史模拟浏览器链路（已被第 8 节真实回归取代）

测试账号：管理员测试账号（页面登录成功）。

测试输入：

```text
小区门口消防通道被纸箱长期完全堵塞，同时三轮车摊贩长期占用半条人行道经营。
```

AI 流在此次验证时受模型供应商 `402 Payment Required` 阻断，因此用浏览器网络拦截模拟 AI 的报告/地址追问事件；登录、页面、Java 地址搜索代理、地址选择、按钮门槛和提交载荷均为真实运行环境。

验证结果：

1. 无地址消息进入 `ask_address` 阶段，没有直接建单。
2. 地址搜索框出现；浏览器 AMap `PlaceSearch` 失败后自动切换服务端搜索。
3. 服务端返回 8 条候选；点击“东新四路”后地址变为 `三元区 东新四路`。
4. 选中地址后“确认地址并建单”由禁用变为可点击。
5. 第二次提交的 `interrupt_reply` 包含：
   - `address: 三元区 东新四路`
   - `longitude: 117.638652`
   - `latitude: 26.270497`
   - 对应 `draft.categoryList` 和 `request_id`
6. 模拟 `task_accepted` 后页面显示“已受理，正在创建隐患任务”。

## 3. 线上健康检查

- Python `http://127.0.0.1:8000/api/ai/health`：200
- Java `http://127.0.0.1:8080/api/ai/health`：200
- 公网前端 `https://safety.onlyliyuu.online/`：200

## 4. 截图

![地址搜索候选](./screenshots/2026-11-28-address-flow/01-address-search.png)

![选择地址后确认按钮可用](./screenshots/2026-11-28-address-flow/02-address-selected.png)

![模拟受理后页面状态](./screenshots/2026-11-28-address-flow/03-task-accepted.png)

## 5. 历史限制（已于第 8 节解除）

- 历史验证时生产模型请求 `dialogue_planner` / `report` 返回 `402 Payment Required`，该限制已在本轮修复并解除。
- 历史记录中的“创建中”来自浏览器拦截；第 8 节使用的是真实 `task_accepted`、真实轮询和真实落库。
- 地址搜索的真实服务端代理已通过线上 Java 接口验证；浏览器 `PlaceSearch` 失败原因属于 JS Key 权限/配额，不影响服务端降级搜索。

## 5.1 历史布局验证

前述线上截图只注入了短占位文本，不能代表完整报告。补充一张带完整多隐患报告正文的布局截图；源码中 `.bubble-content` 与 `.interrupt-confirm-card` 同属一个 `.chat-bubble`。

![完整报告与建单卡在同一消息容器](./screenshots/2026-11-28-address-flow/04-full-report-with-task-card.png)

该历史截图使用浏览器拦截模拟 AI 报告内容，仅用于验证前端布局。真实模型报告质量已在第 8 节重新验证。

## 6. 原建单卡与地址弹窗

- 卡片地址字段为只读，展示模型识别地址或“未识别到具体地址”。
- 卡片不再提供直接地址输入框。
- “搜索 / 更改地址”按钮打开可视化弹窗。
- 弹窗提供关键词搜索、地图区域、候选地址列表和“使用此地址”确认按钮。
- 历史模拟点击验证：弹窗返回 8 条候选，选择后卡片回填 `三元区 东新四路`。

![地址搜索弹窗](./screenshots/2026-11-28-address-flow/08-address-modal.png)

![选择后只读回填](./screenshots/2026-11-28-address-flow/09-address-selected-readonly.png)

## 7. A 类槽位与报告表达

- `can_offer_task_creation` 仍要求 `missing=[]` 且 `report_mode != preliminary`。
- 新增测试 `test_missing_a_class_slot_blocks_task_creation`，确认缺少 A 类槽位时不会提供建单入口。
- 报告输出新增 `_strip_report_meta`，并增加提示词约束，移除“上一轮已建议……结论不再重复……增量如下”这类过程性复述。

## 8. 最终真实 OpenDesign + Java/MQ 回归

本节结果来自真实线上环境，未使用浏览器网络 Mock。

### 8.1 信息不足场景

输入：

```text
小区门口消防通道被东西堵了。
```

结果：

- OpenDesign 返回追问：“消防通道是被什么东西堵住的？”
- 页面没有出现建单卡。
- 地址确认未提前触发。
- 截图：`./screenshots/2026-11-28-address-flow/10-real-a-class-followup.png`

### 8.2 双隐患完整报告与地址门禁

输入：

```text
请对以下现场情况出具完整隐患报告：小区门口消防通道被纸箱和废旧家具长期完全堵塞，同一位置有三轮车摊贩长期占用约半条人行道经营，影响居民通行。现场没有冒烟、明火或人员被困。
```

真实结果：

- 同时识别：
  - `消防安全 / 消防通道占用`
  - `交通与通行 / 占道经营/乱堆乱放`
- 报告不含问句。
- 报告不含“上一轮已建议 / 结论不再重复 / 增量如下”等过程旁白。
- 无具体地址时出现建单卡，但“确认建单”保持禁用。
- 弹窗内只输入“三明市三元区东新四路”时，“使用此地址”保持禁用。
- 搜索返回 8 条候选；点击候选后按钮启用。
- 回填后来源标签为“搜索选择地址”，地址为 `三元区 东新四路`。
- 真实提交请求：
  - `request_id: req-42685b9680cd4c74aa8664149d0217c1`
  - `hazard_id: 10765`
- 工单详情同时显示两类隐患和坐标 `117.638652, 26.270497`。

截图：

- `./screenshots/2026-11-28-address-flow/11-real-full-report-address-phase.png`
- `./screenshots/2026-11-28-address-flow/12-real-address-query-blocked.png`
- `./screenshots/2026-11-28-address-flow/13-real-address-candidates.png`
- `./screenshots/2026-11-28-address-flow/14-real-address-selected-two-hazards.png`
- `./screenshots/2026-11-28-address-flow/15-real-task-accepted.png`
- `./screenshots/2026-11-28-address-flow/16-real-task-created.png`
- `./screenshots/2026-11-28-address-flow/17-real-ticket-detail.png`

### 8.3 本轮额外根因修复

真实输入中的“三轮车摊贩占用人行道经营”最初没有激活 `traffic` Skill，因为该 Skill 的路由关键词缺少“摊贩、摆摊、占道、人行道、三轮车”等常见表达。补充关键词后：

- 路由结果：`["fire", "traffic"]`
- Planner 输出：`fire_lane_blocked` + `road_occupancy`
- 工单落库保留两类隐患。

### 8.4 部署一致性

- 前端发布备份：`/var/www/safety-platform.bak-20261128T224614`
- Traffic Skill 备份：
  - `/home/ubuntu/ai-module/skills/traffic/SKILL.md.bak-20261128T222800`
  - `/home/ubuntu/ai-module/skills/traffic/SKILL.md.bak-20261128T225800`
- 线上健康：
  - 前端：200
  - Python AI：200
  - Java actuator：200

### 8.5 已处理：首页轮播 403

首页已办结轮播功能已于 2026-11-29 正式下线。组件引用和 `/api/hazard?status=3&current=1&size=8` 请求均已删除，该 403 问题关闭。
