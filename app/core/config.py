from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):

    DATABASE_URL: str = ""

    REDIS_URL: str = "redis://localhost:6379/0"

    VAULT_URL: str = ""

    VAULT_TOKEN: str = ""

    VAULT_AGENT_URL: str = "http://127.0.0.1:8007"

    NOMBA_BASE_URL: str = "https://api.nomba.com"

    NOMBA_WEBHOOK_SECRET: str = ""

    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    JWT_SECRET: str = "change-me-in-production"

    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
    ]

    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""

    FRONTEND_URL: str = "http://localhost:3000"

    INVITE_EXPIRE_HOURS: int = 48


    class Config:

        env_file = ".env"


__all__ = ['settings']
