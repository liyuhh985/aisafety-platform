-- Testcontainers MySQL 8 专用初始化脚本（仅用于集成测试，与生产实体/迁移对齐）

CREATE TABLE IF NOT EXISTS tb_user (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    email       VARCHAR(128) NULL,
    password    VARCHAR(255) NULL,
    nickname    VARCHAR(64)  NULL,
    avatar      VARCHAR(512) NULL,
    role        INT          NOT NULL DEFAULT 0,
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tb_hazard (
    id               BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id          BIGINT        NOT NULL,
    image_url        VARCHAR(512)  NULL,
    hazard_types     VARCHAR(255)  NOT NULL,
    description      TEXT          NULL,
    longitude        DECIMAL(10,6) NULL,
    latitude         DECIMAL(10,6) NULL,
    address          VARCHAR(512)  NULL,
    district         VARCHAR(100)  NULL,
    severity         INT           NOT NULL DEFAULT 1,
    status           INT           NOT NULL DEFAULT 0,
    handler_id       BIGINT        NULL,
    reviewed         INT           NULL,
    report           MEDIUMTEXT    NULL,
    create_time      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    withdrawn_at     DATETIME      NULL,
    withdrawn_by     BIGINT        NULL,
    withdrawn_reason VARCHAR(500)  NULL,
    request_id       VARCHAR(64)   NULL,
    UNIQUE KEY uk_tb_hazard_request_id (request_id),
    INDEX idx_hazard_user (user_id, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tb_hazard_action (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    hazard_id   BIGINT       NOT NULL,
    operator_id BIGINT       NOT NULL,
    action_type VARCHAR(64)  NOT NULL,
    remark      VARCHAR(500) NULL,
    create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_action_hazard (hazard_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tb_file_asset (
    id            BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id       BIGINT       NOT NULL,
    bucket        VARCHAR(64)  NOT NULL,
    object_key    VARCHAR(255) NOT NULL,
    original_name VARCHAR(255) NULL,
    content_type  VARCHAR(128) NULL,
    size_bytes    BIGINT       NULL,
    status        VARCHAR(32)  NOT NULL,
    visibility    VARCHAR(32)  NOT NULL,
    claim_token   VARCHAR(64)  NULL,
    expires_at    DATETIME     NULL,
    create_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_file_user_status (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tb_vector_sync_outbox (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    source_table    VARCHAR(64)   NOT NULL,
    doc_id          BIGINT        NOT NULL,
    operation       VARCHAR(16)   NOT NULL,
    status          VARCHAR(20)   NOT NULL,
    claim_version   INT           NOT NULL DEFAULT 0,
    retry_count     INT           NOT NULL DEFAULT 0,
    next_retry_time DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_at       DATETIME      NULL,
    last_error      VARCHAR(1000) NULL,
    create_time     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_vector_sync_due (status, next_retry_time),
    INDEX idx_vector_sync_stale (status, locked_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tb_resource_cleanup_outbox (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    target          VARCHAR(16)   NOT NULL,
    ref_id          BIGINT        NULL,
    source_table    VARCHAR(64)   NULL,
    bucket          VARCHAR(64)   NULL,
    object_key      VARCHAR(255)  NULL,
    status          VARCHAR(20)   NOT NULL,
    claim_version   INT           NOT NULL DEFAULT 0,
    retry_count     INT           NOT NULL DEFAULT 0,
    next_retry_time DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_at       DATETIME      NULL,
    last_error      VARCHAR(1000) NULL,
    create_time     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    update_time     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_resource_cleanup_due (status, next_retry_time),
    INDEX idx_resource_cleanup_stale (status, locked_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT IGNORE INTO tb_user (id, email, password, nickname, role)
VALUES (1, 'it-user@example.com', 'noop', 'it-user', 0);
