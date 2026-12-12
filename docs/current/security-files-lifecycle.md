# 安全、文件生命周期、状态机、限流与缓存

> 状态：current
> 最后核对：2026-11-26
> 事实来源：Spring Security/JWT、UserService、HazardService、FileUploadService、RateLimitAspect、相关测试。

## 1. 认证与会话撤销

JWT 包含 `userId、role、jti、authVersion`。

Filter 流程：

```text
Authorization: Bearer <token>
 -> 验签/过期校验
 -> Redis 白名单：session:<jti> == userId:role
 -> Redis authVersion == token.sv
 -> 构建 Authentication + authorities
```

- 退出：删除当前 jti 活跃会话。
- 修改角色：递增用户级 authVersion，并撤销该用户全部活跃 jti。
- 当前没有 Refresh Token。
- Redis 是认证依赖；不可用时应失败关闭，而不是默认放行。

## 2. 权限

- 粗粒度角色：普通用户 / 管理员 / 处理人员。
- 细粒度对象规则：创建人撤回、handler 只能处理自己的工单、文件只能上传者读取。
- Controller 做角色拦截，Service 继续做归属和状态校验，防止仅靠 URL 导致横向越权。
- 匿名地图仅返回脱敏点位，不含用户、地址、描述、图片和报告。

## 3. 工单状态机

| status | 含义 | 主要操作 |
|---|---|---|
| 0 | 待处理 | 派单、处理人接单、创建人撤回 |
| 1 | 已派单/处理中 | 处理人开始、管理员改派/撤回 |
| 2 | 整改中 | 处理人完成、管理员撤回 |
| 3 | 待验收/已完成 | 管理员通过或驳回 |
| 4 | 已驳回 | 终态 |
| 5 | 已撤回 | 票面关闭；普通用户/处理人不可见，管理员可见 |

规则：

- 所有流转使用条件 UPDATE/CAS，旧状态不匹配返回 409。
- 非法跳转与越权区分 403/404/409。
- 每次流转写 `HazardAction` 审计记录。
- 批量审核逐条独立处理并跳过失败项，属于部分成功语义。
- 同一工单只能执行一次终审，不能由后提交覆盖前提交。

## 4. 文件生命周期

```text
上传 -> MinIO 私有对象 + tb_file_asset(TEMP)
 -> 业务绑定：条件更新 TEMP -> ATTACHED
 -> 读取：登录 + fileId 归属校验
 -> 业务删除：数据库状态更新 + 清理 Outbox
 -> worker 删除 MinIO 对象，失败退避重试
```

关键点：

- 不暴露 MinIO 公网 URL；objectKey 由服务端生成。
- 不接受任意 imageUrl，只接受当前用户上传的 fileId。
- TEMP 由定时任务清理；ATTACHED 不会被普通过期任务删除。
- 上传元数据失败时尽力删除已写入对象；生产化仍需孤儿对象扫描。
- 删除对象不是数据库事务的一部分，使用 Outbox 做最终一致清理。

## 5. 限流与邮件滥用防护

- `@RateLimit` + `RateLimitAspect` + Redisson `RRateLimiter`。
- SpEL 从方法参数生成限流 key。
- 当前使用 `RateType.OVERALL`，key 已按业务维度拼接。
- 超限抛 `BusinessException(429)`，GlobalExceptionHandler 同步返回 HTTP 429。
- 注册发码前必须通过一次性图形验证码；挑战 120 秒过期、消费即删除，连续错误 5 次后作废。
- 发信同时受邮箱冷却、邮箱小时/日限额、IP 小时/日限额和全局分钟/小时/日预算约束。
- SMTP 连续失败达到阈值后打开熔断，期间不再调用邮件服务；成功发送后清除连续失败计数。
- 限流 key 中的邮箱与 IP 使用 SHA-256 摘要，避免把原始个人信息写入 Redis key。
- 风险：图形验证码是本地速度限制手段，不等同于成熟的第三方人机风控；高风险环境仍应在 Nginx/WAF 叠加边缘限流。

## 6. 多级缓存

- 隐患详情：Caffeine L1 + Redis L2 + MySQL。
- 状态流转后失效详情缓存和列表缓存。
- 详情缓存可在事务提交后失效，避免回滚时提前清缓存。
- 列表缓存与详情缓存口径必须分别维护。
- 热点回源、穿透和缓存版本仍需进一步治理。

## 7. 向量与语料一致性

- 语料 DELETE 收紧为管理员权限。
- 删除语料后写 `tb_vector_sync_outbox`。
- worker 通过内部接口删除向量，claim version + 退避重试。
- 删除成功但状态回写失败会重试；向量删除必须幂等。

## 8. 已知边界

- 没有 Refresh Token、设备管理、细粒度 RBAC/ABAC。
- 没有病毒扫描、分片上传和完整的孤儿对象巡检。
- Redis 连接异常时的认证降级策略需要按安全等级明确。
- 邮件发信已有全局预算，但验证码挑战仍是本地图形方案，尚未接入设备指纹或第三方人机风控。
- 缓存一致性没有完整压测和线上指标。
