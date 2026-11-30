"""Settings loaded from the environment (.env). Nothing site-specific is hard-coded."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Identity
    app_site_name: str = "A Court of Record Administrative Services"
    app_domain: str = "localhost"
    app_base_url: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000/api/v1"
    cors_allowed_origins: list[str] = []
    cookie_domain: str | None = None
    app_env: str = "development"
    app_default_language: str = "en"
    app_languages: list[str] = ["en", "es"]
    app_timezone: str = "America/New_York"

    # Storage
    archive_root: str = "/archive"
    library_source_root: str = "/library_source"

    # Database / cache
    database_url: str = "postgresql+asyncpg://cor_app:cor_app@localhost:5432/court_of_record"
    redis_url: str = "redis://localhost:6379/0"
    embedding_dimensions: int = 1024

    # Security
    app_secret_key: str = "dev-only-change-me"
    pii_encryption_key: str = ""
    folder_master_key: str = ""
    lookup_hash_pepper: str = ""

    # Agents / GRAM
    agent_master_key: str = ""
    agent_allowed_cidrs: list[str] = ["10.10.0.0/24"]
    gram_webhook_url: str | None = None
    gram_webhook_secret: str = ""
    publish_alert_repeat_hours: int = 3
    admin_alert_email: str | None = None

    # Retention (GRAM decisions)
    folder_retention_days: int = 90
    account_inactivity_days: int = 365
    board_thread_inactivity_days: int = 365
    free_full_cases_per_day: int = 3

    # Adapters
    payment_provider: str = "stub"
    sms_provider: str = "stub"
    price_label: str = "Monthly price"
    price_note: str = "Introductory, subject to change"


@lru_cache
def get_settings() -> Settings:
    return Settings()
