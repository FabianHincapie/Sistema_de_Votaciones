"""Configuración de la aplicación leída desde variables de entorno."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Variables de entorno de la API (ver `.env.example`)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://votes:votes@localhost:5432/votes"
    test_database_url: str = "postgresql+psycopg://votes:votes@localhost:5432/votes_test"

    auth_enabled: bool = True
    jwt_secret_key: str = "cambia-esta-clave"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    admin_username: str | None = None
    admin_password: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Devuelve una única instancia de configuración (cacheada)."""
    return Settings()


settings = get_settings()
