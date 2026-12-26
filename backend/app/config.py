from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    SANDBOX_ADMIN_ID: str = ""
    MONITOR_TARGETS: str = "http://127.0.0.1:8100/health"
    OLLAMA_MODEL: str = ""
    OLLAMA_URL: str = "http://127.0.0.1:11434"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = ""
    OPENAI_USER_ID: str = ""
    PROMETHEUS_URL: str = "http://127.0.0.1:9090"
    LOKI_URL: str = "http://127.0.0.1:3100"
    TEMPO_URL: str = "http://127.0.0.1:3200"
    OTLP_URL: str = ""
    REDIS_URL: str = ""
    TEMPORAL_ADDRESS: str = ""
    LATENCY_LIMIT_MS: int = 2000
    ERROR_LIMIT_PERCENT: float = 5.0
    PORTAL_HEALTH_URL: str = "http://127.0.0.1:5000/health"
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_PORT: int
    POSTGRES_HOST: str = "127.0.0.1"
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8"
    )


settings = Settings()
