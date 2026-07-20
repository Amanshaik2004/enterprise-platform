-- Initialize MySQL database for Enterprise Platform
CREATE DATABASE IF NOT EXISTS enterprise_platform
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'platform'@'%' IDENTIFIED BY 'platform_secret';
GRANT ALL PRIVILEGES ON enterprise_platform.* TO 'platform'@'%';
FLUSH PRIVILEGES;

-- Production-safe configuration
SET GLOBAL max_connections = 500;
SET GLOBAL innodb_buffer_pool_size = 2 * 1024 * 1024 * 1024;
SET GLOBAL innodb_log_file_size = 512 * 1024 * 1024;
SET GLOBAL innodb_flush_log_at_trx_commit = 2;
SET GLOBAL innodb_lock_wait_timeout = 50;
SET GLOBAL sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION';
