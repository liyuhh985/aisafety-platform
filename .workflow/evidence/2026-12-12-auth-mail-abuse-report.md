# 注册发码安全加固完成报告

## 完成情况

- 目标：关闭注册验证码接口被自动化扫描和邮件滥用的风险，并完成生产发布与真实发码冒烟。
- 基线：`origin/main@391f5b0f6585b3b9a75ec1835ade00e58ea76f1b`
- 任务分支：`codex/fix-auth-mail-abuse`
- 实现提交：`88278e2`、`a83463f`、`37d9b77`、`0a8f589`
- PR：[#68](https://github.com/liyuhh985/aisafety-platform/pull/68)，已合并。
- 合并提交：`2c5ce29a4beb5c4b2e8c1d85fc3a1cf40c58c6d4`
- 完成时间：2026-12-12 22:40 +08:00

## 事故依据

- 2026-12-12 00:41–01:05，单一来源对 `/api/auth/*` 发起 805 次请求，其中 `/api/auth/code` 538 次。
- 请求载荷包含 `bxss.me`、XSS、路径穿越、`/etc/passwd`、`WEB-INF/web.xml` 等自动化扫描特征。
- 发码接口有 18 次成功进入发信逻辑，44 次被原 IP 限流拦截。
- 证据来源：服务器 `/var/log/nginx/access.log`、`/home/ubuntu/safety-backend.log`。

## 改动

- 新增一次性图形验证码挑战 `/api/auth/captcha`，120 秒过期，最多 5 次错误，成功后原子删除。
- `captchaId` 在 DTO 与 Service 双重校验为 UUID；错误次数使用独立 Redis 命名空间，关闭后缀 Key 碰撞绕过。
- 新增邮箱冷却、邮箱小时/日、IP 小时/日、全局分钟/小时/日预算；邮箱与 IP 在 Redis Key 中使用 SHA-256 摘要。
- 新增 SMTP 连续失败熔断；连接、认证、DNS、Socket、SMTP 4xx、MAIL FROM/AUTH 等基础设施错误计数，明确收件人永久错误不触发全局熔断。
- `BusinessException(429/503)` 现在返回真实 HTTP 状态，不再使用 HTTP 200 + 业务码。
- 注册页接入挑战获取与刷新；人机验证只在发码时校验，不阻断后续注册提交。
- 新增真实 Redis Testcontainers 用例 `AuthMailAbuseIT`，覆盖挑战一次性消费、碰撞拒绝、所有预算窗口和熔断。

## 代码验证证据

- `.\mvnw.cmd test`：退出码 0，212 项测试，0 失败、0 错误、0 跳过。
- `npm test --prefix frontend`：退出码 0，33 项测试全部通过。
- `npm run build --prefix frontend`：退出码 0，Vite 生产构建成功。
- PR CI：Run `48985036953`、`48985041137` 全部成功，包含 Java Testcontainers IT。
- 合并后 main CI：Run `48985528521` 成功，Docs Link Check Run `48985528448` 成功。
- 服务器 Redis 临时 Key 脚本验证：
  - Captcha：`ok=1 reuse=0 wrong=-2 exhausted=-1`。
  - 发信预算：`first=0 cooldown=-2 budget=2`。
  - 熔断：`calls=0 0 0 0 1 opened=1`。
- 真实 SMTP 异常分类验证：`RCPT_451_INFRA=true`、`WRAPPED_RCPT_451_INFRA=true`、`MAIL_FROM_550_INFRA=true`、`RCPT_550_INFRA=false`。
- 单测报告：`safety-service/target/surefire-reports`、`safety-web/target/surefire-reports`。

## 生产部署证据

- 后端产物 SHA-256：`23eddd54b92a09719ca43eb4dba30ecf399cad6638505b7acd57414b89706003`。
- 后端已部署到 `/home/ubuntu/safety-backend.jar`，进程健康检查 `health=200`。
- 前端已发布到 `/var/www/safety-platform`，公网首页 `200`，`captcha_public=200`，新版 `LoginView-7dQSUvLx.js` 已上线。
- Nginx 配置检查成功并已 reload。
- 回滚备份：
  - `/home/ubuntu/safety-backend.jar.bak-20261212T223250`
  - `/var/www/safety-platform.bak-20261212T223250`
- 真实发码冒烟：
  - 缺少人机挑战：HTTP `400`。
  - 正确挑战发码：HTTP `200`，业务码 `200`。
  - Redis 邮件验证码存在：`email_code_exists=1`。
  - 挑战已消费：`captcha_consumed=0`。
  - 错误次数 Key 未残留：`attempts_exists=0`。
  - 收件目标为服务器已配置发件邮箱本身，未在证据中记录邮箱地址或验证码。

## 审查结论

- 审查方式：只读验证子代理，三轮增量复查。
- 第一轮：发现 CAPTCHA Key 碰撞、前端 `required` 回归、收件人错误误触熔断、真实 Redis 覆盖不足。
- 第二轮：发现 IT cooldown 用例错误、预算窗口覆盖不足、临时 SMTP 子类分类顺序错误。
- 最终审查：`0a8f589` 结论为 Ready，无阻塞问题。
- 剩余风险：本地图形验证码是速度限制，不替代边缘 WAF/第三方风控；仍建议更换专用 no-reply SMTP 账号。

## 分支与工作树

- PR #68 已合并，远端任务分支已删除。
- 本地任务分支已删除，当前工作树位于 `main@2c5ce29`。
- 工作树：当前主工作树，无额外任务 worktree。

## 后续

- 观察生产发码量、HTTP 429/503、SMTP 失败率和邮件退信趋势。
- 建议后续更换专用 no-reply SMTP 账号，并在 Nginx/WAF 增加边缘限流。
- 若出现异常放量，按备份路径回滚后端或前端并立即停止发信。

## 停止条件检查

- [x] 验收标准全部有代码、测试或审查证据。
- [x] 没有范围外改动。
- [x] 项目状态已更新。
- [x] 任务分支和工作树已按规则清理。
- [x] 基线、实现提交、PR 和合并 commit 已记录。
- [x] 生产部署、健康检查和真实发码冒烟已完成。
- [x] 下一步动作已记录。
