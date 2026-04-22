"""Application configuration with SQLite fallback for development."""
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite:///./shorts.db"
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")

    app_env: str = "development"
    log_level: str = "INFO"
    artifacts_dir: str = "./artifacts"
    log_dir: str = "./logs"

    worker_pool_size: int = 1
    job_lease_ttl_seconds: int = 300
    heartbeat_interval_seconds: int = 30

    tailscale_hostname: str = "shorts-hub"


@lru_cache
def get_settings() -> Settings:
    return Settings()