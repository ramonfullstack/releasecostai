from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    # Admin/migration connection (superuser in local dev). Never used by request handlers.
    database_url: str = "postgresql://releasecostai:releasecostai@localhost:5433/releasecostai"
    # Runtime connection. Must be a non-superuser role so Postgres RLS applies.
    app_database_url: str = "postgresql://releasecostai_app:releasecostai_app@localhost:5433/releasecostai"
    repository_mode: str = "memory"  # memory | postgres
    redis_url: str = "redis://localhost:6379"
    auth_mode: str = "header"  # header (dev) | oidc (prod)
    default_tenant_id: str = "00000000-0000-0000-0000-000000000001"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
