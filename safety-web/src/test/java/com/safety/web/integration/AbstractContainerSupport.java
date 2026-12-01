package com.safety.web.integration;

import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.MySQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.utility.DockerImageName;

import java.time.Instant;
import java.time.ZoneId;

/**
 * 共享 Testcontainers 容器基类（MySQL 8 + RabbitMQ 3.13 + Redis 7）。
 *
 * <p>采用 JVM 级静态单例容器，避免多个 *IT 类之间重复启停容器；
 * 由 Testcontainers Ryuk 守护容器在测试进程退出后统一清理。
 */
@ActiveProfiles("integration-test")
public abstract class AbstractContainerSupport {

    private static final String JVM_MYSQL_TZ = resolveMysqlZoneOffset();

    protected static final MySQLContainer<?> MYSQL = new MySQLContainer<>(
            DockerImageName.parse("mysql:8.0.36"))
            .withDatabaseName("safety_platform")
            .withUsername("root")
            .withPassword("test")
            // 保持 MySQL CURRENT_TIMESTAMP 与测试 JVM LocalDateTime.now() 同偏移，消除本地/CI 跨时区差异
            .withCommand("--default-time-zone=" + JVM_MYSQL_TZ)
            .withInitScript("db/schema-test.sql");

    private static String resolveMysqlZoneOffset() {
        String id = ZoneId.systemDefault().getRules().getOffset(Instant.now()).getId();
        return "Z".equals(id) ? "+00:00" : id;
    }

    protected static final RabbitMQContainer RABBITMQ = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management-alpine"));

    private static final String REDIS_TEST_PASSWORD = "it-redis-pass";

    protected static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2-alpine"))
            .withExposedPorts(6379)
            .withCommand("redis-server", "--requirepass", REDIS_TEST_PASSWORD);

    static {
        MYSQL.start();
        RABBITMQ.start();
        REDIS.start();
    }

    @DynamicPropertySource
    static void registerContainerProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.driver-class-name", () -> "com.mysql.cj.jdbc.Driver");
        registry.add("spring.datasource.url", MYSQL::getJdbcUrl);
        registry.add("spring.datasource.username", MYSQL::getUsername);
        registry.add("spring.datasource.password", MYSQL::getPassword);

        registry.add("spring.rabbitmq.host", RABBITMQ::getHost);
        registry.add("spring.rabbitmq.port", RABBITMQ::getAmqpPort);
        registry.add("spring.rabbitmq.username", RABBITMQ::getAdminUsername);
        registry.add("spring.rabbitmq.password", RABBITMQ::getAdminPassword);
        // 缩短测试重试退避，快速触发 3 次耗尽与 MessageRecoverer 兜底路径
        registry.add("spring.rabbitmq.listener.simple.retry.enabled", () -> "true");
        registry.add("spring.rabbitmq.listener.simple.retry.max-attempts", () -> "3");
        registry.add("spring.rabbitmq.listener.simple.retry.initial-interval", () -> "100ms");
        registry.add("spring.rabbitmq.listener.simple.retry.multiplier", () -> "1");

        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.database", () -> "0");
        registry.add("spring.data.redis.password", () -> REDIS_TEST_PASSWORD);

        // JwtUtil 要求 secret >= 32 字节且禁止使用占位关键词
        registry.add("jwt.secret", () -> "0123456789abcdef0123456789abcdef0123456789abcdef");
        registry.add("ai.internal-token", () -> "integration-test-internal-token-value");
        registry.add("minio.endpoint", () -> "http://127.0.0.1:9000");
        registry.add("minio.access-key", () -> "it-minio-access");
        registry.add("minio.secret-key", () -> "it-minio-secret");
        registry.add("minio.bucket", () -> "safety-images");
        // 避免定时 worker 在测试期间抢占 Outbox 测试数据
        registry.add("vector-sync.delete.poll-delay-ms", () -> "3600000");
    }
}
