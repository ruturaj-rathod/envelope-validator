from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    API_PREFIX: str = "/api"
    SERVICE_NAME: str = "envelope-validator"
    VERSION: str = "0.1.0"

    COMMODITY_MATCH_THRESHOLD: float = 0.70

    LLM_API: Optional[str] = None
    LLM_API_KEY: Optional[str] = None
    LLM_TIMEOUT: float = 10.0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


settings = Settings()
