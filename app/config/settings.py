from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, MySQLDsn, RedisDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field("Enterprise Platform", alias="APP_NAME")
    app_version: str = Field("1.0.0", alias="APP_VERSION")
    app_env: Literal["development", "staging", "production"] = Field(
        "development", alias="APP_ENV"
    )
    app_debug: bool = Field(False, alias="APP_DEBUG")
    app_secret_key: str = Field(..., alias="APP_SECRET_KEY", min_length=32)
    app_allowed_hosts: str = Field("*", alias="APP_ALLOWED_HOSTS")
    app_cors_origins: list[str] = Field(
        ["http://localhost:3000"], alias="APP_CORS_ORIGINS"
    )
    app_contact_name: str = Field("Platform Team", alias="APP_CONTACT_NAME")
    app_contact_email: str = Field("platform@enterprise.com", alias="APP_CONTACT_EMAIL")
    app_license_name: str = Field("Proprietary", alias="APP_LICENSE_NAME")
    app_default_role: str = Field("user", alias="APP_DEFAULT_ROLE")
    app_system_actor: str = Field("system", alias="APP_SYSTEM_ACTOR")
    app_cors_allow_methods: list[str] = Field(
        ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        alias="APP_CORS_ALLOW_METHODS",
    )
    app_cors_allow_headers: list[str] = Field(
        ["Authorization", "Content-Type", "X-Request-ID", "X-Tenant-ID", "X-Correlation-ID"],
        alias="APP_CORS_ALLOW_HEADERS",
    )
    app_cors_expose_headers: list[str] = Field(
        ["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset"],
        alias="APP_CORS_EXPOSE_HEADERS",
    )
    app_cors_max_age: int = Field(600, alias="APP_CORS_MAX_AGE", ge=0)
    app_default_page_size: int = Field(20, alias="APP_DEFAULT_PAGE_SIZE", ge=1, le=1000)
    app_docs_url: str | None = Field("/docs", alias="APP_DOCS_URL")
    app_redoc_url: str | None = Field("/redoc", alias="APP_REDOC_URL")
    app_openapi_url: str | None = Field("/openapi.json", alias="APP_OPENAPI_URL")

    # Database
    db_engine: str = Field("sqlite", alias="DB_ENGINE")
    db_driver: str = Field("aiosqlite", alias="DB_DRIVER")
    db_host: str = Field("", alias="DB_HOST")
    db_port: int = Field(0, alias="DB_PORT")
    db_user: str = Field("", alias="DB_USER")
    db_password: str = Field("", alias="DB_PASSWORD")
    db_database: str = Field("platform_dev.db", alias="DB_DATABASE")
    db_pool_size: int = Field(5, alias="DB_POOL_SIZE", ge=1, le=100)
    db_max_overflow: int = Field(10, alias="DB_MAX_OVERFLOW", ge=0, le=200)
    db_pool_pre_ping: bool = Field(False, alias="DB_POOL_PRE_PING")
    db_echo: bool = Field(False, alias="DB_ECHO")
    db_hide_parameters: bool = Field(True, alias="DB_HIDE_PARAMETERS")

    # Redis / Cache
    redis_url: RedisDsn = Field("redis://localhost:6379/0", alias="REDIS_URL")
    redis_password: str = Field("", alias="REDIS_PASSWORD")
    redis_socket_timeout: int = Field(5, alias="REDIS_SOCKET_TIMEOUT")
    redis_socket_connect_timeout: int = Field(5, alias="REDIS_SOCKET_CONNECT_TIMEOUT")

    @property
    def redis_url_str(self) -> str:
        return str(self.redis_url)

    @property
    def database_url(self) -> str:
        if self.db_engine == "sqlite":
            return f"{self.db_engine}+{self.db_driver}:///./{self.db_database}"
        return (
            f"{self.db_engine}+{self.db_driver}://"
            f"{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_database}"
        )

    @property
    def database_url_sync(self) -> str:
        if self.db_engine == "sqlite":
            return f"{self.db_engine}:///./{self.db_database}"
        return (
            f"{self.db_engine}+pymysql://"
            f"{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_database}"
        )

    # Celery
    celery_broker_url: RedisDsn = Field(
        "redis://localhost:6379/1", alias="CELERY_BROKER_URL"
    )
    celery_result_backend: RedisDsn = Field(
        "redis://localhost:6379/2", alias="CELERY_RESULT_BACKEND"
    )
    celery_task_always_eager: bool = Field(False, alias="CELERY_TASK_ALWAYS_EAGER")
    celery_worker_concurrency: int = Field(4, alias="CELERY_WORKER_CONCURRENCY")
    celery_task_serializer: str = Field("json", alias="CELERY_TASK_SERIALIZER")
    celery_result_serializer: str = Field("json", alias="CELERY_RESULT_SERIALIZER")
    celery_accept_content: list[str] = Field(
        ["json"], alias="CELERY_ACCEPT_CONTENT"
    )
    celery_task_track_started: bool = Field(True, alias="CELERY_TASK_TRACK_STARTED")
    celery_task_time_limit: int = Field(3600, alias="CELERY_TASK_TIME_LIMIT", ge=60)
    celery_task_soft_time_limit: int = Field(3000, alias="CELERY_TASK_SOFT_TIME_LIMIT", ge=30)
    celery_worker_max_tasks_per_child: int = Field(
        1000, alias="CELERY_WORKER_MAX_TASKS_PER_CHILD", ge=1
    )
    celery_worker_prefetch_multiplier: int = Field(
        1, alias="CELERY_WORKER_PREFETCH_MULTIPLIER", ge=1
    )
    celery_result_expires: int = Field(86400, alias="CELERY_RESULT_EXPIRES", ge=60)
    celery_task_max_retries: int = Field(3, alias="CELERY_TASK_MAX_RETRIES", ge=0)
    celery_task_default_retry_delay: int = Field(
        30, alias="CELERY_TASK_DEFAULT_RETRY_DELAY", ge=1
    )

    @property
    def celery_broker_url_str(self) -> str:
        return str(self.celery_broker_url)

    @property
    def celery_result_backend_str(self) -> str:
        return str(self.celery_result_backend)

    # Rate Limiting
    rate_limit_enabled: bool = Field(True, alias="RATE_LIMIT_ENABLED")
    rate_limit_default: str = Field("100/minute", alias="RATE_LIMIT_DEFAULT")
    rate_limit_auth_endpoints: str = Field(
        "20/minute", alias="RATE_LIMIT_AUTH_ENDPOINTS"
    )
    rate_limit_password_reset: str = Field("5/hour", alias="RATE_LIMIT_PASSWORD_RESET")

    # Cache
    cache_enabled: bool = Field(True, alias="CACHE_ENABLED")
    cache_ttl_default: int = Field(300, alias="CACHE_TTL_DEFAULT")
    cache_ttl_user: int = Field(600, alias="CACHE_TTL_USER")
    cache_ttl_config: int = Field(3600, alias="CACHE_TTL_CONFIG")
    cache_prefix: str = Field("platform", alias="CACHE_PREFIX")

    # Security
    security_bcrypt_rounds: int = Field(12, alias="SECURITY_BCRYPT_ROUNDS", ge=4, le=31)
    security_jwt_algorithm: str = Field("HS256", alias="SECURITY_JWT_ALGORITHM")
    security_jwt_access_token_expire_minutes: int = Field(
        30, alias="SECURITY_JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    security_jwt_refresh_token_expire_days: int = Field(
        7, alias="SECURITY_JWT_REFRESH_TOKEN_EXPIRE_DAYS"
    )
    security_encryption_key: str | None = Field(None, alias="SECURITY_ENCRYPTION_KEY")
    security_session_timeout_minutes: int = Field(
        60, alias="SECURITY_SESSION_TIMEOUT_MINUTES"
    )
    security_max_login_attempts: int = Field(5, alias="SECURITY_MAX_LOGIN_ATTEMPTS")
    security_lockout_duration_minutes: int = Field(
        15, alias="SECURITY_LOCKOUT_DURATION_MINUTES"
    )
    security_password_scheme: str = Field("bcrypt", alias="SECURITY_PASSWORD_SCHEME")
    security_refresh_token_type: str = Field("refresh", alias="SECURITY_REFRESH_TOKEN_TYPE")
    security_password_reset_token_type: str = Field(
        "password_reset", alias="SECURITY_PASSWORD_RESET_TOKEN_TYPE"
    )
    security_password_reset_token_expire_hours: int = Field(
        1, alias="SECURITY_PASSWORD_RESET_TOKEN_EXPIRE_HOURS", ge=1
    )
    security_auth_scheme: str = Field("Bearer", alias="SECURITY_AUTH_SCHEME")
    security_permission_wildcard: str = Field("*", alias="SECURITY_PERMISSION_WILDCARD")

    # Secure Headers
    secure_hsts_enabled: bool = Field(True, alias="SECURE_HSTS_ENABLED")
    secure_hsts_max_age: int = Field(31536000, alias="SECURE_HSTS_MAX_AGE")
    secure_hsts_include_subdomains: bool = Field(
        True, alias="SECURE_HSTS_INCLUDE_SUBDOMAINS"
    )
    secure_xss_protection: bool = Field(True, alias="SECURE_XSS_PROTECTION")
    secure_xss_protection_value: str = Field(
        "1; mode=block", alias="SECURE_XSS_PROTECTION_VALUE"
    )
    secure_content_type_nosniff: bool = Field(
        True, alias="SECURE_CONTENT_TYPE_NOSNIFF"
    )
    secure_content_type_options_value: str = Field(
        "nosniff", alias="SECURE_CONTENT_TYPE_OPTIONS_VALUE"
    )
    secure_frame_deny: bool = Field(True, alias="SECURE_FRAME_DENY")
    secure_frame_options_value: str = Field("DENY", alias="SECURE_FRAME_OPTIONS_VALUE")
    secure_content_security_policy: str = Field(
        "default-src 'self'; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' https://fastapi.tiangolo.com; font-src 'self' https://cdn.jsdelivr.net",
        alias="SECURE_CONTENT_SECURITY_POLICY"
    )
    secure_referrer_policy: str = Field(
        "strict-origin-when-cross-origin", alias="SECURE_REFERRER_POLICY"
    )
    secure_permissions_policy: str = Field(
        "camera=(), microphone=(), geolocation=()", alias="SECURE_PERMISSIONS_POLICY"
    )
    secure_cache_control: str = Field("no-store", alias="SECURE_CACHE_CONTROL")
    secure_pragma: str = Field("no-cache", alias="SECURE_PRAGMA")

    # WAF
    waf_enabled: bool = Field(True, alias="WAF_ENABLED")
    waf_rules_path: str = Field(
        "/etc/platform/waf/rules.json", alias="WAF_RULES_PATH"
    )
    waf_block_status_code: int = Field(403, alias="WAF_BLOCK_STATUS_CODE", ge=400, le=599)
    waf_error_code: str = Field("FORBIDDEN", alias="WAF_ERROR_CODE")
    waf_block_message: str = Field(
        "Request blocked by security policy", alias="WAF_BLOCK_MESSAGE"
    )

    # Logging
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    log_format: Literal["json", "text"] = Field("json", alias="LOG_FORMAT")
    log_output: Literal["stdout", "file"] = Field("stdout", alias="LOG_OUTPUT")
    log_file: str = Field("/var/log/platform/app.log", alias="LOG_FILE")
    log_text_format: str = Field(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        alias="LOG_TEXT_FORMAT",
    )
    log_silenced_loggers: list[str] = Field(
        ["uvicorn", "uvicorn.access", "sqlalchemy.engine"],
        alias="LOG_SILENCED_LOGGERS",
    )

    # Monitoring
    monitoring_enabled: bool = Field(True, alias="MONITORING_ENABLED")
    monitoring_metrics_path: str = Field("/metrics", alias="MONITORING_METRICS_PATH")
    monitoring_health_path: str = Field("/health", alias="MONITORING_HEALTH_PATH")

    # OpenTelemetry
    otel_service_name: str = Field(
        "enterprise-platform", alias="OTEL_SERVICE_NAME"
    )
    otel_exporter_otlp_endpoint: str = Field(
        "http://localhost:4317", alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )
    otel_traces_sampler: str = Field(
        "parentbased_traceidratio", alias="OTEL_TRACES_SAMPLER"
    )
    otel_traces_sampler_arg: float = Field(0.1, alias="OTEL_TRACES_SAMPLER_ARG")

    # ELK
    elasticsearch_hosts: list[str] = Field(
        ["http://localhost:9200"], alias="ELASTICSEARCH_HOSTS"
    )
    elasticsearch_index_prefix: str = Field(
        "platform", alias="ELASTICSEARCH_INDEX_PREFIX"
    )

    # Compliance
    compliance_gdpr_enabled: bool = Field(True, alias="COMPLIANCE_GDPR_ENABLED")
    compliance_audit_retention_days: int = Field(
        365, alias="COMPLIANCE_AUDIT_RETENTION_DAYS", ge=90
    )
    compliance_audit_exclude_paths: list[str] = Field(
        ["/health", "/metrics", "/docs"], alias="COMPLIANCE_AUDIT_EXCLUDE_PATHS"
    )

    # Storage
    storage_backend: Literal["local", "s3"] = Field("local", alias="STORAGE_BACKEND")
    storage_local_path: str = Field("/data/storage", alias="STORAGE_LOCAL_PATH")
    storage_local_url_prefix: str = Field(
        "/storage/{folder}/{timestamp}/{filename}", alias="STORAGE_LOCAL_URL_PREFIX"
    )
    storage_default_content_type: str = Field(
        "application/octet-stream", alias="STORAGE_DEFAULT_CONTENT_TYPE"
    )
    storage_s3_bucket: str | None = Field(None, alias="STORAGE_S3_BUCKET")
    storage_s3_region: str = Field("us-east-1", alias="STORAGE_S3_REGION")
    storage_s3_access_key: str | None = Field(None, alias="STORAGE_S3_ACCESS_KEY")
    storage_s3_secret_key: str | None = Field(None, alias="STORAGE_S3_SECRET_KEY")
    storage_max_file_size: int = Field(
        10_485_760, alias="STORAGE_MAX_FILE_SIZE", ge=1, le=1073741824
    )

    # Email
    email_backend: Literal["smtp", "console"] = Field("smtp", alias="EMAIL_BACKEND")
    email_host: str = Field("localhost", alias="EMAIL_HOST")
    email_port: int = Field(587, alias="EMAIL_PORT")
    email_user: str | None = Field(None, alias="EMAIL_USER")
    email_password: str | None = Field(None, alias="EMAIL_PASSWORD")
    email_use_tls: bool = Field(True, alias="EMAIL_USE_TLS")
    email_from: str = Field("noreply@platform.com", alias="EMAIL_FROM")

    # Integrations
    integration_timeout_seconds: int = Field(30, alias="INTEGRATION_TIMEOUT_SECONDS")
    integration_max_retries: int = Field(3, alias="INTEGRATION_MAX_RETRIES")
    integration_retry_backoff: float = Field(2.0, alias="INTEGRATION_RETRY_BACKOFF")
    integration_health_check_timeout: int = Field(
        5, alias="INTEGRATION_HEALTH_CHECK_TIMEOUT", ge=1
    )

    # Event System
    event_log_retention_days: int = Field(90, alias="EVENT_LOG_RETENTION_DAYS", ge=1)
    webhook_default_timeout: int = Field(10, alias="WEBHOOK_DEFAULT_TIMEOUT", ge=1)
    webhook_max_retries: int = Field(3, alias="WEBHOOK_MAX_RETRIES", ge=0)
    webhook_retry_delays: list[int] = Field(
        [60, 300, 900], alias="WEBHOOK_RETRY_DELAYS"
    )
    scheduler_enabled: bool = Field(True, alias="SCHEDULER_ENABLED")

    # OAuth2
    oauth_token_expire_minutes: int = Field(60, alias="OAUTH_TOKEN_EXPIRE_MINUTES")
    oauth_code_expire_minutes: int = Field(10, alias="OAUTH_CODE_EXPIRE_MINUTES")

    # Social Login
    social_google_client_id: str = Field("", alias="SOCIAL_GOOGLE_CLIENT_ID")
    social_google_client_secret: str = Field("", alias="SOCIAL_GOOGLE_CLIENT_SECRET")
    social_github_client_id: str = Field("", alias="SOCIAL_GITHUB_CLIENT_ID")
    social_github_client_secret: str = Field("", alias="SOCIAL_GITHUB_CLIENT_SECRET")

    # Auth error messages (i18n-ready)
    auth_error_invalid_credentials: str = Field(
        "Invalid credentials", alias="AUTH_ERROR_INVALID_CREDENTIALS"
    )
    auth_error_account_locked: str = Field(
        "Account is temporarily locked", alias="AUTH_ERROR_ACCOUNT_LOCKED"
    )
    auth_error_account_deactivated: str = Field(
        "Account is deactivated", alias="AUTH_ERROR_ACCOUNT_DEACTIVATED"
    )
    auth_error_user_not_found: str = Field(
        "User not found or inactive", alias="AUTH_ERROR_USER_NOT_FOUND"
    )
    auth_error_auth_required: str = Field(
        "Authentication required", alias="AUTH_ERROR_AUTH_REQUIRED"
    )
    auth_error_invalid_token: str = Field(
        "Invalid token payload", alias="AUTH_ERROR_INVALID_TOKEN"
    )
    auth_error_user_deactivated: str = Field(
        "User account is deactivated", alias="AUTH_ERROR_USER_DEACTIVATED"
    )
    auth_error_user_locked: str = Field(
        "User account is locked", alias="AUTH_ERROR_USER_LOCKED"
    )

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.app_env == "production":
            if self.app_debug:
                raise ValueError("DEBUG must be False in production")
            if self.app_secret_key == "change-me-to-a-long-random-string":
                raise ValueError("SECRET_KEY must be changed in production")
            if self.security_bcrypt_rounds < 12:
                raise ValueError("BCRYPT_ROUNDS must be >= 12 in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
