# 注册发码安全加固完成报告

## 完成情况

- 目标：关闭注册验证码接口被自动化扫描和邮件滥用的风险。
- 基线：`origin/main@391f5b0f6585b3b9a75ec1835ade00e58ea76f1b`
- 任务分支：`codex/fix-auth-mail-abuse`
- 实现提交：`88278e2`、`a83463f`、`37d9b77`、`0a8f589`
- 完成时间：2026-12-12 21:50 +08:00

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

## 验证证据

- `.\mvnw.cmd test`：退出码 0，212 项测试，0 失败、0 错误、0 跳过。
- `npm test --prefix frontend`：退出码 0，33 项测试全部通过。
- `npm run build --prefix frontend`：退出码 0，Vite 生产构建成功。
- `git diff --check 391f5b0..0a8f589`：无空白错误；最后一次仅清理测试文件 CRLF 后的尾随空白。
- 服务器 Redis 临时 Key 脚本验证：
  - Captcha：`ok=1 reuse=0 wrong=-2 exhausted=-1`。
  - 发信预算：`first=0 cooldown=-2 budget=2`。
  - 熔断：`calls=0 0 0 0 1 opened=1`。
- 真实 SMTP 异常分类验证：`RCPT_451_INFRA=true`、`WRAPPED_RCPT_451_INFRA=true`、`MAIL_FROM_550_INFRA=true`、`RCPT_550_INFRA=false`。
- 真实 Redis `AuthMailAbuseIT` 已由 `mvn test` 编译；本机无 Docker，未执行容器运行门禁。
- 单测报告：`safety-service/target/surefire-reports`、`safety-web/target/surefire-reports`。

## 审查结论

- 审查方式：只读验证子代理，三轮增量复查。
- 第一轮：发现 CAPTCHA Key 碰撞、前端 `required` 回归、收件人错误误触熔断、真实 Redis 覆盖不足。
- 第二轮：发现 IT cooldown 用例错误、预算窗口覆盖不足、临时 SMTP 子类分类顺序错误。
- 最终审查：`0a8f589` 结论为 Ready，无阻塞问题。
- 剩余风险：本机无 Docker，`AuthMailAbuseIT` 的容器实跑需由 CI `mvn verify` 完成；本地图形验证码是速度限制，不替代边缘 WAF/第三方风控。

## 分支与工作树

- 合并 commit / PR：暂无（尚未推送、合并或部署）。
- 本地分支：保留，等待 CI/PR。
- 远端分支：未创建。
- 工作树：保留当前主工作树。

## 未完成或后续

- 推送 `codex/fix-auth-mail-abuse` 并创建 draft PR。
- 在 CI 执行 `.\mvnw.cmd verify`，确认 `AuthMailAbuseIT` 容器运行全绿。
- CI 全绿后合并、删除任务分支，再单独执行生产部署和真实发码冒烟。
- 建议后续更换专用 no-reply SMTP 账号，并在 Nginx/WAF 增加边缘限流。

## 停止条件检查

- [x] 验收标准全部有代码、测试或审查证据。
- [x] 没有范围外改动。
- [x] 项目状态已更新。
- [ ] 任务分支和工作树已按规则清理，或记录了保留原因（当前保留等待 CI/PR）。
- [x] 基线和实现提交已记录。
- [x] 下一步动作已记录。
