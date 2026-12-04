# 完成报告

## 完成情况

- 目标：在不破坏本机无 Docker 条件下 `mvn test` 快速构建的前提下，为主项目接入 `Maven Failsafe (*IT)` + `Testcontainers`（真实 MySQL 8 + RabbitMQ 3.13 + Redis 7）故障注入集成测试套件与双栈 `GitHub Actions CI` 流水线。
- 改动：
  - `pom.xml`：显式配置 `maven-surefire-plugin`（仅运行 `**/*Test.java` / `**/*Tests.java`）与 `maven-failsafe-plugin`（绑定 `integration-test` 与 `verify` 生命周期运行 `**/*IT.java`）。
  - `safety-web/pom.xml`：新增 `org.testcontainers:junit-jupiter`、`mysql`、`rabbitmq` 测试依赖（注：`*IT.java` 全部置于 `safety-web` 统一拉起上下文，`safety-service/pom.xml` 未重复引入）。
  - `safety-web/src/test/resources/db/schema-test.sql`：新增与线上实体/迁移一致的集成测试 MySQL 8 DDL（含 `uk_tb_hazard_request_id`、`tb_vector_sync_outbox`、`tb_resource_cleanup_outbox`）。
  - `safety-web/src/test/java/com/safety/web/integration/AbstractContainerSupport.java`：新增静态单例共享容器基类（MySQL 8 + RabbitMQ 3.13 + Redis 7），配置 `@ActiveProfiles("integration-test")`、容器时区对齐 JVM、快速重试间隔（`100ms / 3次`）及调度轮询隔离。
  - `safety-web/src/test/java/com/safety/web/integration/HazardCreateFaultInjectionIT.java`：新增 F1（重复 MQ 幂等与 `uk_tb_hazard_request_id` 唯一索引拦截）、F2（重试耗尽触发 `MessageRecoverer` 发带 `X-Trace-Id` 的 `FAILED` 回执与原消息入 `dlq`）、F3（缺失 `requestId` 毒丸消息直入 `dlq`）故障注入测试。
  - `safety-web/src/test/java/com/safety/web/integration/OutboxFencingIT.java`：新增 F4（`tb_vector_sync_outbox` 租约超时回收与 `claim_version` Fencing Token 并发防覆盖测试）。
  - `.github/workflows/ci.yml`：新增 `java-ci`（JDK 21 + Maven 缓存 + `mvn -B test` + `mvn -B verify` + 报告上传）与 `python-ci`（Python 3.11 + pip 缓存 + `pytest -q --ignore=tests/test_memory_store.py`）。
- 完成时间：2026-12-01

## 验证证据

- 命令 1：`E:\develop\apache-maven-3.9.4-bin\apache-maven-3.9.4\bin\mvn.cmd -f E:\java\newProject\pom.xml -B clean test`
  - 退出码：`0`（`BUILD SUCCESS`，耗时 `26.813 s`）
  - 结论：全模块 36 个测试源文件（含 3 个新增容器集成测试源码）编译通过；Surefire 运行 `188` 项单元测试（`safety-service: 102`，`safety-web: 86`）全部通过，且 `*IT.java` 未在无 Docker 环境下被误触发。
- 命令 2：`E:\python\python.exe -m pytest -q --ignore=tests/test_memory_store.py`（目录 `E:\java\newProject\ai-module`）
  - 退出码：`0`
  - 结论：`1110 passed, 3 skipped, 6 subtests passed in 171.37s`。
- 命令 3：`E:\python\python.exe -c "import yaml; data = yaml.safe_load(open(r'E:\java\newProject\.github\workflows\ci.yml', encoding='utf-8')); print('YAML_OK', list(data.keys()), list(data['jobs'].keys()))"`
  - 退出码：`0`
  - 结论：输出 `YAML_OK ['name', True, 'jobs'] ['java-ci', 'python-ci']`。
- 命令 4（云端真实 Docker 容器 CI 实跑）：`gh run watch 46585157668 -R liyuhh985/aisafety-platform --exit-status`（对应提交 `281f292`）
  - 退出码：`0`
  - 结论：`Python Offline Deterministic Suite`（`1m1s`，`1110 passed, 3 skipped, 6 subtests passed in 34.76s`）与 `Java Unit & Testcontainers IT`（`1m57s`，Surefire `188` 单测 + Failsafe `4` 项真容器 `HazardCreateFaultInjectionIT` 3 项 & `OutboxFencingIT` 1 项全通过，`BUILD SUCCESS`）双作业全绿。
- 证据路径：
  - GitHub Actions 绿灯 Run：`https://github.com/liyuhh985/aisafety-platform/actions/runs/46585157668`
  - 只读验证子代理日志：`C:\Users\21556\.gemini\antigravity\brain\a7123423-587a-4c18-afe9-96730bf9dff5\.system_generated\logs\transcript.jsonl`
  - Maven 验证输出：`C:\Users\21556\.gemini\antigravity\brain\a7123423-587a-4c18-afe9-96730bf9dff5\.system_generated\steps\17\output.txt`
  - Pytest 验证输出：`C:\Users\21556\.gemini\antigravity\brain\a7123423-587a-4c18-afe9-96730bf9dff5\.system_generated\tasks\task-18.log`

## 审查结论

- 审查方式：本地由只读验证子代理（`a7123423-587a-4c18-afe9-96730bf9dff5`）核对并复跑；云端由 `ubuntu-latest` GitHub Actions Runner（Run `#46585157668`）真实拉起 `mysql:8.0.36` / `rabbitmq:3.13-management-alpine` / `redis:7.2-alpine` 实测验收。
- 已排查并解决的云端真实环境问题：
  1. GitHub Runner Docker Engine API 拒绝 `1.32` $\rightarrow$ 升级 `testcontainers.version=1.21.4` 并新增 `docker-java.properties` (`api.version=1.44`)；
  2. 无 `.env` 环境下 Python `MiMoVisionClient()` 缺 Key $\rightarrow$ `ci.yml` `python-ci` 注入哑测试环境变量；
  3. Redisson 对空字符串 `""` 密码发 `AUTH` 被无密码 Redis 拒绝 $\rightarrow$ 容器配置 `--requirepass it-redis-pass` 对齐；
  4. MySQL 8 默认 `DATETIME` 对 `>=500ms` 时间戳四舍五入进位 1 秒导致 `OutboxFencingIT` 查空 $\rightarrow$ 屏蔽后台 worker 并短轮询跨过整秒边界。
- 剩余风险：
  1. `tb_resource_cleanup_outbox` 虽已建表，F4 当前实测对象聚焦于 `tb_vector_sync_outbox`；
  2. 代码走查发现的 `HazardServiceImpl.createAi` 唯一索引冲突同事务 RR 回查风险按契约暂未改生产代码，已列入 `.workflow/project-status.md` 后续待办。

## 未完成或后续

- 另开修复契约评估是否将 `HazardServiceImpl.createAi` 唯一索引冲突后的回查抽离至 `REQUIRES_NEW` 独立事务并补充真并发 `*IT` 验证；
- 如需补齐 `tb_resource_cleanup_outbox` 的 F4 覆盖，可在 `OutboxFencingIT` 扩展对应断言。

## 停止条件检查

- [x] 本地与云端真容器全量验收标准均有真实命令及 Run URL 证据。
- [x] 没有范围外改动（未修改 `src/main`、现有单测及 `.frontend-latest/`）。
- [x] 项目状态、任务契约与面试题库均已同步更新。
- [x] 下一步动作已记录。
