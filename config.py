from pydantic_settings import BaseSettings
from pathlib import Path



class Settings(BaseSettings):
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str
    DB_NAME: str = "banking_db"

    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    ENCRYPTION_KEY: str

    APP_NAME: str = "NetBanking API"
    DEBUG: bool = True

    class Config:
        env_file =  ".env"
        env_file_encoding = "utf-8"


settings = Settings()