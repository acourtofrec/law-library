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
    # Store and social links shown in the site footer (blank = hidden until the account exists)
    app_store_url: str = ""
    play_store_url: str = ""
    social_links: str = ""     # "Facebook=https://...,YouTube=https://...,X=https://..."
    # Member services (GRAM, 2026-12-02)
    notary_fee_cents_per_act: int = 1000        # C.G.S. § 3-95 cap as amended by P.A. 26-81 (eff. 2026-07-01)
    print_cents_per_page: int = 100             # each printed page, every copy
    print_handling_cents: int = 1000            # per order
    postage_estimate_cents: int = 1390          # Priority Mail Flat Rate Envelope, retail, from 2026-10-05 (temporary)
    print_same_day_cutoff: str = "14:00"        # orders paid before this time (America/New_York) mail that day
    archive_root: str = "/archive"
    library_source_root: str = "/library_source"
    max_upload_bytes: int = 200 * 1024 * 1024      # per file
    upload_chunk_bytes: int = 5 * 1024 * 1024

    # Database / cache
    database_url: str = "postgresql+asyncpg://cor_app:cor_app@localhost:5432/court_of_record"
    redis_url: str = "redis://localhost:6379/0"
    embedding_dimensions: int = 1024

    # Security
    app_secret_key: str = "dev-only-change-me"
    pii_encryption_key: str = ""
    folder_master_key: str = ""
    lookup_hash_pepper: str = ""
    session_days: int = 30
    session_cookie_name: str = "cor_session"
    code_minutes: int = 15

    # Agents / GRAM
    agent_master_key: str = ""
    agent_allowed_cidrs: list[str] = ["10.10.0.0/24", "172.16.0.0/12", "127.0.0.0/8"]
    gram_webhook_url: str | None = None
    gram_webhook_secret: str = ""
    publish_alert_repeat_hours: int = 3
    admin_alert_email: str | None = None

    # Retention (GRAM decisions)
    folder_retention_days: int = 90
    retention_warning_days: int = 14
    account_inactivity_days: int = 365
    board_thread_inactivity_days: int = 365
    free_full_cases_per_day: int = 3

    # Payments
    payment_provider: str = "stub"
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    price_label: str = "Monthly price"
    price_note: str = "Introductory, subject to change"

    # Email
    mail_from_address: str = "noreply@localhost"
    mail_from_name: str = "A Court of Record Administrative Services"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True

    # Text messages
    sms_provider: str = "stub"
    textbee_base_url: str = ""
    textbee_api_key: str = ""
    textbee_device_id: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""

    # Push alerts (Firebase Cloud Messaging; reaches Android and iPhone)
    fcm_project_id: str = ""
    fcm_service_account_file: str = ""

    # Video
    jitsi_public_url: str = ""
    jitsi_app_id: str = "court_of_record"
    jitsi_app_secret: str = ""

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
