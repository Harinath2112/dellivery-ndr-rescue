from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    database_url: str = "sqlite:///./ndr_rescue.db"
    tms_base_url: str = "https://d2fx6o52qv8n2b.cloudfront.net"
    tms_api_key: str = ""
    enable_eval_endpoints: bool = True
    frontend_url: str = "http://localhost:5173"
    dashboard_username: str = "ops@dellivery.in"
    dashboard_password: str = "dellivery-ops-dev"
    dashboard_auth_secret: str = "change-me-in-production-secret"
    tms_rate_limit_rpm: int = 30
    tms_timeout_seconds: float = 15.0
    tms_max_retries: int = 4
    worker_poll_interval_seconds: int = 60
    reminder_delay_seconds: int = 1800
    enable_background_worker: bool = True

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
