from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # --- Core Application ---
    app_version: str = "0.1.0"
    app_base_url: str = Field(default="http://localhost:8000", alias="APP_BASE_URL")
    frontend_base_url: str = Field(default="http://localhost:3000", alias="FRONTEND_BASE_URL")
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="CORS_ORIGINS",
    )

    # --- Database ---
    database_url: str = Field(
        default="sqlite+aiosqlite:///./data/googly.db",
        alias="DATABASE_URL",
    )

    # --- Optional Firestore Native Write-Through Persistence (Cloud Run) ---
    firestore_sync_enabled: bool = Field(default=False, alias="FIRESTORE_SYNC_ENABLED")
    firestore_project_id: str | None = Field(default=None, alias="FIRESTORE_PROJECT_ID")
    firestore_database: str = Field(default="(default)", alias="FIRESTORE_DATABASE")
    firestore_collection_prefix: str = Field(
        default="googly_",
        alias="FIRESTORE_COLLECTION_PREFIX",
    )

    # --- Security & Encryption ---
    googly_secret_key: str = Field(
        default="change-me-to-a-long-random-secret-at-least-32-chars",
        alias="GOOGLY_SECRET_KEY",
    )
    jwt_access_token_minutes: int = Field(default=10080, alias="JWT_ACCESS_TOKEN_MINUTES")

    # --- AI / Gemini Defaults ---
    default_gemini_model: str = Field(default="gemini-4-hydrogen", alias="DEFAULT_GEMINI_MODEL")
    embedding_model: str = Field(default="gemini-embedding-001", alias="EMBEDDING_MODEL")
    embedding_dimensions: int = Field(default=768, alias="EMBEDDING_DIMENSIONS")
    fallback_gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("FALLBACK_GEMINI_API_KEY", "GEMINI_API_KEY"),
    )

    # --- Optional Google OAuth2 (Docs/Drive + Vertex AI) ---
    google_client_id: str | None = Field(default=None, alias="GOOGLE_CLIENT_ID")
    google_client_secret: str | None = Field(default=None, alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(
        default="http://localhost:8000/api/v1/integrations/google/callback",
        alias="GOOGLE_REDIRECT_URI",
    )

    # --- MCP & SSRF Controls ---
    mcp_allow_local_hosts: str = Field(default="", alias="MCP_ALLOW_LOCAL_HOSTS")
    enable_local_stdio_mcp: bool = Field(
        default=False,
        validation_alias=AliasChoices("ENABLE_LOCAL_STDIO_MCP", "MCP_ENABLE_STDIO"),
    )
    enable_antigravity_sdk: bool = Field(default=False, alias="ENABLE_ANTIGRAVITY_SDK")

    # --- Initial Bootstrap & Seeding ---
    seed_source_dir: str = Field(
        default="/home/gauravgiri/Developer/gdg-ktm/devfest-nepal-2026",
        validation_alias=AliasChoices("SEED_SOURCE_DIR", "DEVFEST_SEED_DIR"),
    )
    googly_admin_email: str = Field(
        default="admin@gdgkathmandu.org",
        alias="GOOGLY_ADMIN_EMAIL",
    )
    googly_admin_password: str = Field(
        default="googly-dev-2026",
        alias="GOOGLY_ADMIN_PASSWORD",
    )
    googly_admin_name: str = Field(
        default="GDG Kathmandu",
        alias="GOOGLY_ADMIN_NAME",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:3000"]

    @property
    def mcp_allow_all_local_hosts(self) -> bool:
        val = self.mcp_allow_local_hosts.strip().lower()
        return val in {"true", "1", "yes", "*"}

    @property
    def mcp_allow_local_hosts_set(self) -> set[str]:
        if self.mcp_allow_all_local_hosts:
            return {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
        return {h.strip().lower() for h in self.mcp_allow_local_hosts.split(",") if h.strip()}

    @property
    def devfest_seed_path(self) -> Path:
        return Path(self.seed_source_dir)

    @property
    def antigravity_sdk_installed(self) -> bool:
        return importlib.util.find_spec("google.antigravity") is not None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
