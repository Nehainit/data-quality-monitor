"""Application configuration."""

from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # LLM
    anthropic_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-4-20250514"

    # Database
    database_url: Optional[str] = None

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"

    # Alerting
    slack_webhook_url: Optional[str] = None
    sendgrid_api_key: Optional[str] = None
    alert_email: Optional[str] = None

    # Thresholds
    anomaly_threshold: float = 2.5
    null_rate_threshold: float = 10.0
    duplicate_rate_threshold: float = 5.0

    # Monitoring
    check_interval_seconds: int = 60

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
