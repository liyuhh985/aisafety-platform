# Skill Routing Decoupling Feasibility Test

> 状态：已部署并通过线上验证
> 日期：2026-11-29
> 范围：`skill_route` 只负责加载 Skill，`understand` 始终保留完整分类空间

## 1. 验证目标

验证以下方案是否成立：

```text
前端未指定大类且会话未锁定
  -> 轻量模型先判断需要加载哪些 Skill
  -> active_skills 只加载对应领域说明
  -> understand 使用完整 taxonomy 独立完成最终分类
```

关键要求：

- 前置路由不写 issues、slots 或 locked_majors；
- 前置路由漏判时，understand 仍能识别未加载 Skill 的大类；
- 关键词改为路由兜底，而不是主门禁；
- 已锁定或前端已选大类时，不重复调用路由模型。

## 2. 实现调整

### `core/skill_router.py`

优先级改为：

```text
locked_majors
  > 前端 selected_major_codes
  > vision_categories
  > 轻量模型路由
  > 关键词兜底
  > fallback
```

- 负面短语在模型调用前拦截；
- 模型路由返回 1~3 个大类；
- 低置信度、解析失败或非法 category 时退回关键词；
- 路由结果只返回 `active_skills/source/confidence`。

### `core/dialogue_understanding.py`

- `_planner_system_prompt()` 始终包含完整大类和小类；
- `active_skill_codes` 不再裁剪 taxonomy；
- Skill body 仍按 `active_skills` 加载，只提供追问 SOP 和报告约束。

## 3. 单元与全量测试

新增/修改测试覆盖：

- 无前端选择时模型路由优先于关键词；
- 模型低置信度时关键词兜底；
- 负面短语不调用模型路由；
- 前端选择和锁定大类优先级保持不变；
- active Skill 不裁剪 Planner 的完整 taxonomy；
- Skill body 仍然只加载激活领域。

全量结果：

```text
1144 passed, 3 skipped, 6 subtests passed
```

## 4. 真实模型验证

使用 OpenDesign `deepseek-v4.1-flash`，不经过浏览器 Mock。

### 案例 A：消防 + 建筑 + 交通

输入：

```text
小区门口消防通道被纸箱堵塞，旁边楼体外墙有明显裂缝，三轮车摊贩长期占用人行道
```

路由结果：

```json
{"active_skills":["fire","building","traffic"],"source":"llm","confidence":0.97}
```

understand 结果：

```text
fire/fire_lane_blocked
building/dangerous_building
traffic/road_occupancy
```

结论：模型路由可以一次加载多个相关 Skill，understand 也能同时识别多条隐患。

### 案例 B：消防 + 电气

输入：

```text
消防通道被占，旁边配电箱冒火花
```

路由结果：

```json
{"active_skills":["fire","utility"],"source":"llm","confidence":0.97}
```

understand 结果：

```text
fire/fire_lane_blocked
utility/distribution_box_fault
```

同时被判定为 `emergency`，说明即时危险护栏仍优先于普通报告。

### 案例 C：域外输入

输入：

```text
今天上海天气怎么样
```

结果：

```text
active_skills=[]
scope=out_of_scope
issues=[]
```

结论：路由模型没有被强行调用成隐患 Skill。

### 案例 D：故意让前置路由漏判

强制：

```json
{"active_skill_codes":["fire"]}
```

输入：

```text
小区门口消防通道被纸箱堵塞，三轮车摊贩长期占用人行道，影响居民通行
```

understand 结果：

```text
fire/fire_lane_blocked
traffic/road_occupancy
```

结论：即使前置路由只加载了 fire Skill，understand 仍能依靠完整 taxonomy 识别 traffic，证明分类空间已经真正解耦。

## 5. 延迟与代价

- 自动判断模式首轮会多一次轻量模型调用；
- 已锁定或前端已选大类时不会重复调用；
- 路由失败有“关键词兜底 -> 全量 taxonomy”两层回退；
- 真实模型首轮路由实测约 2.2–4.3 秒；本次线上函数验证单次约 2.7 秒；\n- 已锁定或前端已选大类时不会重复调用；\n- 路由失败有“关键词兜底 -> 全量 taxonomy”两层回退。

'## 6. 部署结果

- 备份时间戳：`20261129T131046`
- 线上备份：
  - `/home/ubuntu/ai-module/core/skill_router.py.bak-20261129T131046`
  - `/home/ubuntu/ai-module/core/dialogue_understanding.py.bak-20261129T131046`
- 部署哈希：
  - `skill_router.py: 4ab63677ce61ba952d1ea19e6a1ee059b20b234d2cbd917ad1084bc30b3b677a`
  - `dialogue_understanding.py: 693df67828a2e1acf4a8e3a8ec3acefdd92fa74462f295d1fbb16bd50da60775`
- Python AI 服务已重启，`/api/ai/health` 返回 200。

线上函数级结果：

```text
route_skills = fire + building + traffic
understand   = fire_lane_blocked + dangerous_building + road_occupancy
forced fire  = understand 仍输出 fire_lane_blocked + road_occupancy
negative     = active_skills=[]
bm25         = case ids [198, 88, 87]
```

## 7. 页面级验证

### 三隐患输入

页面同时展示：

```text
消防安全 / 消防通道占用
建筑安全 / 危房
交通与通行 / 占道经营/乱堆乱放
```

因为缺少建筑类 A 类槽位，页面进入追问且没有出现建单卡，这是正确的门禁行为。

截图：`docs/evidence/screenshots/2026-11-29-routing-decoupling/01-online-multi-major.png`

### 消防 + 交通完整输入

页面展示：

```text
消防安全 / 消防通道占用
交通与通行 / 占道经营/乱堆乱放
```

完整报告后出现建单卡，地址为空，`确认建单`保持禁用。

截图：`docs/evidence/screenshots/2026-11-29-routing-decoupling/02-online-fire-traffic-address-card.png`

## 8. 当前状态

路由解耦代码、全量测试、真实模型验证、生产部署和页面验证均已完成。Git 改动仍未提交。'

