# GitHub Actions CI 与 Testcontainers 容器集成测试任务契约

- 日期：2026-12-01
- 状态：全量验收闭环完成（本地 `mvn -B clean test` 188 项通过；已推送 `281f292` 并在 GitHub Actions Run `#46585157668` 真实 `ubuntu-latest` Docker Runner 上全绿跑通 `java-ci` 188 单测 + 4 容器 `*IT` 与 `python-ci` 1110 passed；完成报告见 `.workflow/evidence/2026-12-01-ci-testcontainers-report.md`）
- 关联状态：`.workflow/project-status.md`

## 目标

在不破坏本机无 Docker 条件下 `mvn test` 快速绿灯的前提下，为主项目 `E:\java\newProject` 补齐 `Maven Failsafe (*IT)` + `Testcontainers`（真实 MySQL 8 + RabbitMQ）故障注入集成测试套件，以及双栈 `GitHub Actions CI` 自动化门禁流水线，并同步沉淀至面试题库。

## 验收标准

- [ ] 根目录及 `safety-web/safety-service` 引入 `Testcontainers`（`mysql`、`rabbitmq`、`junit-jupiter`）测试依赖与 `maven-failsafe-plugin`；本机无 Docker 运行 `mvn clean test` 全部单元测试通过（基线 `>= 188` 项）。
- [ ] 新增独立测试建表 Schema（仅限 `src/test/resources` 供 Testcontainers MySQL 初始化）与共享容器基类，至少落地 F1～F4 四项 `*IT.java` 集成测试：
  - F1：真实 MySQL 下 `tb_hazard.request_id` 唯一索引防重与并发/重复调用语义验证（若确认同步修复 `HazardServiceImpl` 同事务回查边界则一并覆盖验证，否则另行建单记录现象）；
  - F2：真实 RabbitMQ 下消费异常重试耗尽触发 `MessageRecoverer`，验证带 `X-Trace-Id` 的 `FAILED` 回执队列投递与原消息落入 `hazardCreateDlq`；
  - F3：缺失 `requestId` 的畸形消息直接触发拒绝策略进 `hazardCreateDlq`（不无限重投）；
  - F4：真实 MySQL 下 Outbox（`vector_sync_outbox` / `resource_cleanup_outbox`）`claim_version` Fencing Token 并发抢占，旧版本更新影响行数为 `0`。
- [ ] 新增 `.github/workflows/ci.yml`：包含并行 `java-ci`（JDK 21 + Maven 缓存 + `mvn test` + `mvn verify`）与 `python-ci`（Python 环境 + 依赖缓存 + 离线确定性回归 `pytest -q --ignore=tests/test_memory_store.py`）。
- [ ] 本地执行允许范围内全部验证（Java `mvn clean test`、Python 离线全量回归、`ci.yml` 语法/结构校验、`*IT.java` 编译检查）全绿；并诚实标注由于本机 `NO_DOCKER`，`mvn verify` 真容器运行需推上 GitHub Actions 或有 Docker 环境后最终实跑验收。
- [ ] 同步更新唯一面试题库与 `.workflow/project-status.md`。

## 本次不做什么

- 不修改无关前端代码（`.frontend-latest/`）、不改无关业务接口签名。
- 不在本机无 Docker 时通过修改断言、跳过真实断言或伪造环境变量假装跑过容器测试。
- 不在未获授权下强行改造 `HazardServiceImpl` 事务语义（是否顺带修复 `createAi` 同事务回查边界需用户审批本契约时明确确认）。
- 不把依赖公网大模型 API Key 或私有云库（`106.53.219.214`）的测试塞进 CI 门禁。

## 约束

- 不修改无关代码；超出契约的改动先记录到 `.workflow/project-status.md`。
- 不得修改现有 188 项单元测试断言来迎合通过。
- 同一验证失败连续修复三轮仍无法解决时停止，请求用户决策。
- 实现完成后由只读验证子代理汇总验证结果并写入 `.workflow/evidence/`。

## 停止条件

- 验收标准均具备真实命令/证据，且明确区分“本机已验证项”与“需 CI Docker Runner 最终触发项”。
- 出现需要业务取舍的问题或范围外变更时停止并询问用户。
- 完成报告与工作流状态已更新。

## 验证方式

- 本机 Java 单元测试：`E:\develop\apache-maven-3.9.4-bin\apache-maven-3.9.4\bin\mvn.cmd clean test`（预期退出码 0，保证 `*IT.java` 被 `Surefire` 跳过且不破坏本机无 Docker 构建）。
- 本机测试代码编译：`E:\develop\apache-maven-3.9.4-bin\apache-maven-3.9.4\bin\mvn.cmd test-compile`（确认 `*IT.java` 与 Testcontainers 代码编译无误）。
- 本机 Python 离线回归：`E:\python\python.exe -m pytest -q --ignore=tests/test_memory_store.py`（目录 `E:\java\newProject\ai-module`）。
- CI 工作流文件格式校验：Python YAML 解析与关键字段校验。
- 真容器执行（待用户推送分支或切换有 Docker 环境）：`mvn verify` / GitHub Actions Run 绿灯截图或日志。
- 证据路径：`E:\java\newProject\.workflow\evidence\2026-12-01-ci-testcontainers-report.md`
