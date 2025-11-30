import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # MT5 Settings
    MT5_LOGIN: int
    MT5_PASSWORD: str
    MT5_SERVER: str
    MT5_PATH: str = "" 

    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"

settings = Settings()