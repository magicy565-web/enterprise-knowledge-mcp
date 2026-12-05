from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Enterprise Knowledge MCP"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+asyncpg://ekmcp:change-me@localhost:5432/enterprise_knowledge"

    jwt_secret: str = Field(default="dev-only-change-me-please-32-characters")
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "enterprise-knowledge-mcp"
    jwt_audience: str = "enterprise-knowledge-agents"

    cors_origins: str = ""
    log_level: str = "INFO"

    redis_url: str = "redis://redis:6379/0"

    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin-change-this"
    s3_bucket: str = "enterprise-knowledge"
    s3_region: str = "us-east-1"
    s3_auto_create_bucket: bool = True

    docling_serve_url: str = "http://docling:5001"
    docling_serve_api_key: str = ""
    docling_poll_interval_seconds: float = 2.0
    docling_poll_timeout_seconds: int = 900
    docling_request_timeout_seconds: int = 120

    max_upload_bytes: int = 30 * 1024 * 1024
    allowed_extensions: str = (
        ".pdf,.docx,.doc,.rtf,.pptx,.ppt,.xlsx,.xls,.odt,.ods,.odp,"
        ".txt,.md,.csv,.html,.htm,.png,.jpg,.jpeg,.tif,.tiff,.wav,.mp3,"
        ".mp4,.mov,.webm,.vtt,.eml,.msg,.epub,.pages,.numbers,.key"
    )

    clamav_host: str = ""
    clamav_port: int = 3310
    clamav_required: bool = False
    clamav_timeout_seconds: int = 30

    @model_validator(mode="after")
    def validate_configuration(self):
        if self.app_env.lower() in {"production", "prod"}:
            if self.jwt_secret.startswith("dev-only-") or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be a unique secret of at least 32 characters")
            if self.s3_access_key == "minioadmin" or self.s3_secret_key == "minioadmin-change-this":
                raise ValueError("Production S3 credentials must be changed")
            if not self.docling_serve_url:
                raise ValueError("DOCLING_SERVE_URL is required in production")
            if not self.clamav_required:
                raise ValueError("CLAMAV_REQUIRED must be true in production")
        if self.clamav_required and not self.clamav_host:
            raise ValueError("CLAMAV_HOST is required when CLAMAV_REQUIRED is enabled")
        if self.max_upload_bytes < 1024:
            raise ValueError("MAX_UPLOAD_BYTES must be at least 1024")
        if self.docling_poll_interval_seconds <= 0 or self.docling_poll_timeout_seconds <= 0:
            raise ValueError("Docling polling interval and timeout must be positive")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_extension_set(self) -> set[str]:
        return {item.strip().lower() for item in self.allowed_extensions.split(",") if item.strip()}

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+asyncpg", "+psycopg")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
