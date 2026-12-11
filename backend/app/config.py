from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    app_name: str = "Furven Access Hub"
    database_url: str = "sqlite:///./furven.db"
    jwt_secret: str = Field(min_length=32)
    seed_admin_password: str | None = Field(default=None, min_length=12, max_length=72)
    seed_user_password: str | None = Field(default=None, min_length=12, max_length=72)
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 60 * 24  # 24 hours
    cookie_name: str = "furven_access_token"
    cookie_secure: bool = False  # set True behind HTTPS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("seed_admin_password", "seed_user_password", mode="before")
    @classmethod
    def empty_is_none(cls, value):
        return None if value == "" else value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
