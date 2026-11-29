# Skill Routing Decoupling Execution Plan

> 状态：已完成并上线
> 日期：2026-11-29
> 分支：`codex/address-flow-plan`
> 目标：Skill Route 只加载领域 Skill；Understand 始终使用完整 taxonomy 独立分类

## 1. 目标

把自动判断模式下的 Skill 路由改为：

```text
locked_majors
  > 前端 selected_major_codes
  > vision_categories
  > 轻量模型路由
  > 关键词兜底
  > fallback
```

并把分类空间解耦为：

```text
Skill Route -> active_skills -> 只加载 Skill body
Understand  -> 始终看到完整大类/小类 -> 独立输出 issues
```

## 2. 不可变约束

- 已锁定大类优先级最高；
- 前端已选大类时不得额外调用路由模型；
- `active_skills` 不写 issues、slots、locked_majors；
- `active_skills` 不能裁剪 Understand 的 taxonomy；
- 关键词只能作为兜底，不能抢在模型路由前返回；
- 负面短语不得调用模型、不得加载 Skill；
- BM25、地址确认、A 类门禁、多隐患和建单逻辑不变；
- 任一 Stop Gate 失败立即停止，不部署。

## 3. 文件

- Modify: `ai-module/core/skill_router.py`
- Modify: `ai-module/core/dialogue_understanding.py`
- Modify: `ai-module/tests/test_skill_routing.py`
- Modify: `ai-module/tests/test_skill_prompt_assembly.py`
- Add: `docs/evidence/2026-11-29-skill-routing-decoupling.md`

---

### Step 1：工作区与差异核对

- [x] 确认当前改动包含 Skill 路由和 Prompt 解耦。
- [x] 确认 BM25、地址确认、建单改动未被覆盖。
- [x] 确认 `tmp/` 不纳入本轮。
- [x] 运行 `git diff --check`。

验收：差异可解释，未发现无关文件被修改。

### Step 2：Skill 路由测试

- [x] 无前端/锁定时，模型路由优先于关键词。
- [x] 模型低置信度时，关键词兜底。
- [x] 已锁定和前端选择时不调用模型。
- [x] 负面短语不调用模型。
- [x] 路由模型最多保留 3 个 Skill。

验收：`test_skill_routing.py` 全部通过。

### Step 3：Understand taxonomy 解耦测试

- [x] `_planner_system_prompt(active_skill_codes=["fire"])` 仍包含完整 taxonomy。
- [x] `elevator_trapped` 等未激活小类仍在 Planner 提示词内。
- [x] Skill body 仍按 active skills 注入。
- [x] active skills 不会作为最终分类事实写入。

验收：`test_skill_prompt_assembly.py` 和相关 Planner 测试全部通过。

### Step 4：全量回归

执行：

```powershell
python -m pytest ai-module/tests ai-module/eval/vision/v3/tests/test_v3_manifest.py -q --ignore=ai-module/tests/test_memory_store.py
```

验收：

```text
1144 passed, 3 skipped, 6 subtests passed
```

### Step 5：真实模型可行性验证

使用真实 OpenDesign 小模型，禁止浏览器 Mock。

验证案例：

1. 消防 + 建筑 + 交通：
   - 路由必须加载 3 个 Skill；
   - Understand 必须输出 3 个小类。
2. 消防 + 电气：
   - 路由必须加载 fire + utility；
   - 即时危险信号仍应进入 emergency。
3. 域外输入：
   - 不得加载 Skill、不得输出 issue。
4. 强制前置路由漏判：
   - 只传 `active_skill_codes=["fire"]`；
   - 输入仍包含消防 + 交通；
   - Understand 必须仍能输出 `fire_lane_blocked + road_occupancy`。

验收：四项全部成立。

### Step 6：生产部署前备份

- [x] 备份线上 `core/skill_router.py`。
- [x] 备份线上 `core/dialogue_understanding.py`。
- [x] 上传本地版本并核对 SHA-256。
- [x] 重启 Python AI 服务。
- [x] 确认 `/api/ai/health` 返回 200。

### Step 7：线上函数级验证

- [x] 线上 `route_skills` 对消防 + 建筑 + 交通返回 3 个 Skill。
- [x] 线上强制 fire 路由时，Understand 仍能识别 traffic。
- [x] 线上域外输入返回空 Skill。
- [x] BM25 案例和法规检索仍正常。

### Step 8：线上页面级验证

- [x] 登录线上页面。
- [x] 发送一条多隐患真实输入。
- [x] 页面 taxonomy 标签同时显示多个大类。
- [x] 无地址时进入地址确认，不直接建单。
- [x] 不实际点击建单，除非本轮明确需要创建测试工单。

### Step 9：证据与回滚

- [x] 更新 `docs/evidence/2026-11-29-skill-routing-decoupling.md`。
- [x] 记录部署哈希、健康状态和真实模型输出。
- [x] 记录回滚命令和备份路径。
- [x] 确认 Git 工作区仍未提交。

## 4. Stop Gate

出现以下任一情况立即停止：

- Understand 仍只看到 active Skill 的 taxonomy；
- 模型路由失败后没有关键词/全量 taxonomy 兜底；
- 负面输入加载 Skill；
- 强制火类路由后无法识别交通；
- A 类追问、多隐患或建单链路回归失败；
- 线上健康检查失败。

## 5. 回滚

如线上异常：

```bash
cp -f /home/ubuntu/ai-module/core/skill_router.py.bak-<STAMP> /home/ubuntu/ai-module/core/skill_router.py
cp -f /home/ubuntu/ai-module/core/dialogue_understanding.py.bak-<STAMP> /home/ubuntu/ai-module/core/dialogue_understanding.py
bash /home/ubuntu/restart_ai_tmp.sh
```

