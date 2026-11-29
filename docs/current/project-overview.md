# 项目总览与运行时架构

> 状态：current
> 最后核对：2026-11-29
> 事实来源：当前 Java/Python 代码、测试、`docs/evidence` 与运行配置。

## 1. 项目定位

城市安全隐患 AI 智能处置平台：用户提交图文，系统完成语义理解、范围判定、法规/案例检索、报告生成、建单邀请和工单流转。

定位是“可面试、可讲解、可持续迭代的 AI 后端项目”，不是宣称已完成商业级生产验证的系统。

## 2. 技术栈

### Java 后端

| 项 | 当前实现 |
|---|---|
| 运行环境 | Java 21、Spring Boot 3.3.5、Maven 多模块 |
| Web/认证 | Spring MVC、Spring Security 6、JWT、Redis 活跃会话白名单 |
| 数据访问 | MyBatis-Plus 3.5.7、MySQL |
| 缓存 | Caffeine 本地缓存 + Redis + MySQL 多级缓存 |
| 消息 | Spring AMQP / RabbitMQ |
| 文件 | MinIO 私有对象存储 |
| 流式 | `SseEmitter`、`RestTemplate`、线程池 |
| 限流 | Redisson `RRateLimiter` + AOP/SpEL |
| 观测 | Spring Boot Actuator、Micrometer/Prometheus、日志指标 |

### Python AI 服务

| 项 | 当前实现 |
|---|---|
| 入口 | FastAPI + Uvicorn，`ai-module/server.py` |
| 编排 | LangGraph，`ai-module/core/assistant_graph.py` |
| 模型接入 | OpenAI-compatible API，文本/小模型/视觉槽位 |
| 检索 | MySQL 关键词检索 + Milvus 向量检索（可降级 MySQL） |
| Agent 上下文 | Skill metadata 路由、正文按需加载、工具白名单 |
| 人工确认 | LangGraph `interrupt()` + Redis checkpoint |
| 建单 | 本地 request/outbox 事务 + Relay + RabbitMQ |
| 可靠性 | 取消令牌、结构化输出校验、证据槽位、fail-closed |

## 3. 运行时拓扑

```text
浏览器
  -> Nginx：静态资源 + /api 反代 + SSE
  -> Java :8080
       -> MySQL safety_platform
       -> Redis 6379（会话、缓存、限流）
       -> MinIO（私有图片对象）
       -> Python AI :8000（内部令牌）
       <- RabbitMQ：建单消息 / 回执消息
Python AI :8000
  -> OpenDesign/OpenAI-compatible 模型
  -> Milvus（向量；可降级 MySQL）
  -> 高德地理编码
  -> RabbitMQ worker：Relay / ResultConsumer / Reconciler
```

写入边界：

- Python 只写 `ai_hazard_create_request` 与 `ai_hazard_create_outbox`。
- Java 只写 `tb_hazard` 正式工单。
- 前端只调用 Java `/api`；Python 不直接暴露给浏览器。
- 正式建单只走 MQ，不同步直写。

## 4. 核心业务闭环

```text
注册/登录
 -> 上传图片或文字描述
 -> Java 转发 Python
 -> Python：理解、范围判定、法规/案例检索、报告
 -> SSE 流式返回
 -> 用户确认建单 / 追问地址 / 地图选点
 -> Python 同事务写 request + outbox
 -> Relay 发 RabbitMQ
 -> Java 幂等写 tb_hazard
 -> Java 提交后发成功回执
 -> Python 更新 request 状态
 -> 前端按 requestId 轮询
 -> 管理员派单 -> 处理人整改 -> 管理员验收
```

## 5. 当前能力

- 用户注册登录、JWT + Redis 活跃会话白名单、角色与对象级鉴权。
- 多轮对话、两级隐患分类、范围护栏、危险否决、槽位追问。
- 法规/案例混合检索、大类过滤、检索自评与一次查询改写。
- Skill 按大类路由与上下文按需加载。
- 报告后 `interrupt()` 人工确认，防止模型直接触发正式建单。
- 三类 Outbox：AI 建单、向量删除、MinIO 对象清理。
- 建单 requestId 幂等、唯一索引、回执、DLQ、Reconciler 对账。
- SSE 取消传播、线程池背压、单会话单飞锁。
- 工单 CAS 状态流转、撤回、批量部分成功、`HazardAction` 留痕。
- 文件 TEMP→ATTACHED、私有读取、归属校验、清理补偿。
- Redisson 限流、Caffeine/Redis 多级缓存。
- 视觉诊断集、语义伪标签评估、压测和指标。

## 6. 模型与槽位

当前文本、小模型和视觉默认使用 OpenDesign 的 `deepseek-v4.1-flash`，分别由 `LLM_TEXT_*`、`LLM_SMALL_*`、`LLM_VISION_*` 控制；未单独配置时继承文本槽位。

调用链：

```text
槽位主端点
 -> 瞬时错误重试
 -> 可选跨供应商降级
```

只重试超时、429、5xx、连接中断等瞬时错误；流式只在尚未输出任何 token 时降级。

## 7. 明确边界

- 没有独立 rerank 模型；混合检索为向量优先 + 关键词补位。
- 没有人工 gold 视觉数据集；160 张为双模型共识伪标签。
- 语义复核 `qv-pseudo-v1` 未通过质量门禁，运行时默认 `shadow`。
- Python Agent 当前按单实例部署设计；checkpoint 目标覆盖单实例重启恢复，不是多实例一致性。
- 无 CI；部署以手工 Runbook 为主。
- 没有 Nacos、Gateway、OpenFeign、Kafka、Kubernetes、vLLM 的生产集成。
- 压测 50 并发 / 500 单达到 `p95=9.062s`；100 并发 / 1000 单暴露 2 vCPU MySQL 死锁边界，不代表生产无限容量。

## 8. 代码目录

```text
safety-common/   公共常量、异常、JWT 工具
safety-pojo/     DTO、实体、VO
safety-service/  业务服务、Mapper、状态机、缓存、文件上传
safety-web/      Controller、Security、AI 客户端、SSE、MQ worker
ai-module/       FastAPI、LangGraph、检索、模型、评估、MQ worker
tools/           面试代码讲解页等开发工具
docs/current/    当前真相层
docs/evidence/   实验与压测证据
docs/deployment/ 部署 Runbook
```
