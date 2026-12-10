from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql://releasecostai:releasecostai@localhost:5432/releasecostai"
    redis_url: str = "redis://localhost:6379"
    auth_mode: str = "header"  # header (dev) | oidc (prod)
    default_tenant_id: str = "00000000-0000-0000-0000-000000000001"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
