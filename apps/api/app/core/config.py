import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = Field(
        default_factory=lambda: "production"
        if os.environ.get("VERCEL_ENV") in {"production", "preview"}
        else "development"
    )
    # Admin/migration connection (superuser in local dev). Never used by request handlers.
    database_url: str = "postgresql://releasecostai:releasecostai@localhost:5433/releasecostai"
    # Runtime connection. Must be a non-superuser role so Postgres RLS applies.
    app_database_url: str = "postgresql://releasecostai_app:releasecostai_app@localhost:5433/releasecostai"
    repository_mode: str = "memory"  # memory | postgres
    redis_url: str = "redis://localhost:6379"
    auth_mode: str = "header"  # header (dev) | oidc (prod)
    oidc_jwks_url: str = ""
    oidc_issuer: str = ""
    oidc_audience: str = "releasecostai-api"
    oidc_tenant_claim: str = "tenant_id"
    oidc_roles_claim: str = "roles"
    default_tenant_id: str = "00000000-0000-0000-0000-000000000001"
    # Comma-separated browser origins allowed to call the API. Defaults to the
    # local Next.js dev server; set it to the deployed web origin in production.
    cors_allow_origins: str = "http://localhost:3000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


settings = Settings()
