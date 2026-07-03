from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):

    APP_ENV : str 
    
    DATABASE_URL: str 

    REDIS_URL: str 

    VAULT_URL: str = ""

    VAULT_AGENT_URL: str 

    NOMBA_BASE_URL: str = "https://api.nomba.com"

    NOMBA_WEBHOOK_SECRET: str 

    CELERY_BROKER_URL: str 

    CELERY_RESULT_BACKEND: str 

    JWT_SECRET: str 

    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:8000",
        "http://47.77.205.240",
        "https://carepay-be.duckdns.org",
        "https://carepay-web.netlify.app",
        
    ]

    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""

    FRONTEND_URL: str = "https://carepay-web.netlify.app"

    INVITE_EXPIRE_HOURS: int = 48

    
    class Config:

        env_file = ".env"


__all__ = ['settings']
