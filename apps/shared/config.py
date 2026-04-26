import re
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_db_scheme(cls, v: str) -> str:
        return re.sub(r"^postgres(?:ql)?://", "postgresql+asyncpg://", v)

    anthropic_api_key: str = ""
    openai_api_key: str = ""
    tavily_api_key: str = ""

    x_api_key: str = ""
    x_api_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""

    secret_key: str
    jwt_expire_days: int = 7

    active_project_slug: str = "kbtu-bot"
    data_dir: Path = Field(default=Path("./data"))
    shortener_base_url: str = "http://localhost:8000"
    marketer_cron: str = "0 10 * * 1,3,5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
