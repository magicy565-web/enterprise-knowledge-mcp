from functools import lru_cache
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')
    app_name: str = 'Enterprise Knowledge MCP'
    app_env: str = 'development'
    api_v1_prefix: str = '/api/v1'
    database_url: str = 'postgresql+asyncpg://ekmcp:change-me@localhost:5432/enterprise_knowledge'
    jwt_secret: str = Field(default='dev-only-change-me-please-32-characters')
    jwt_algorithm: str = 'HS256'
    jwt_issuer: str = 'enterprise-knowledge-mcp'
    jwt_audience: str = 'enterprise-knowledge-agents'
    cors_origins: str = ''
    log_level: str = 'INFO'
    @model_validator(mode='after')
    def validate_production_secrets(self):
        if self.app_env.lower() in {'production', 'prod'} and (self.jwt_secret.startswith('dev-only-') or len(self.jwt_secret) < 32):
            raise ValueError('JWT_SECRET must be a unique secret of at least 32 characters in production')
        return self
    @property
    def cors_origin_list(self):
        return [item.strip() for item in self.cors_origins.split(',') if item.strip()]

@lru_cache(maxsize=1)
def get_settings():
    return Settings()

settings = get_settings()
