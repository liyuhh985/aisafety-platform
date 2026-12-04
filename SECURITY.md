# Security Policy

请勿在公开 Issue 中提交以下内容：

- 真实 API Key、Token、JWT Secret、数据库密码
- 私钥、证书或完整连接字符串
- 可直接利用的认证绕过、越权或文件访问漏洞细节

如发现安全问题，请使用 GitHub 的私密漏洞报告入口联系维护者。维护者确认修复后，再公开非敏感复盘。

本项目会启用 Secret Scanning、Push Protection、Dependabot 和 Dependency Review。发现凭据泄露时，应立即轮换凭据并从 Git 历史中清除，而不是只删除当前文件。
