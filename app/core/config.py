from pydantic_settings import BaseSettings


class Settings(BaseSettings):

    DATABASE_URL:str

    REDIS_URL:str

    VAULT_URL:str

    VAULT_TOKEN:str

    NOMBA_URL:str = (
        "https://api.nomba.com"
    )


    class Config:

        env_file=".env"



settings=Settings()