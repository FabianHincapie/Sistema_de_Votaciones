"""Configuración de la aplicación leída desde variables de entorno."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PLACEHOLDER_JWT_SECRET = "cambia-esta-clave"
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Variables de entorno de la API (ver `.env.example`)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://votes:votes@localhost:5432/votes"
    test_database_url: str = "postgresql+psycopg://votes:votes@localhost:5432/votes_test"

    auth_enabled: bool = True
    # Sin valor por defecto: la API no arranca si falta JWT_SECRET_KEY.
    jwt_secret_key: str = Field(min_length=1)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    # Costo de bcrypt (2^rounds iteraciones). 12 es el valor recomendado; solo las pruebas lo bajan.
    bcrypt_rounds: int = Field(default=12, ge=4, le=31)

    admin_username: str | None = None
    admin_password: str | None = None

    def security_warnings(self) -> list[str]:
        """Avisos sobre configuración insegura, para mostrarlos al arrancar."""
        warnings = []
        if not self.auth_enabled:
            warnings.append(
                "AUTH_ENABLED=false: los endpoints NO exigen token. Úsalo solo para depurar."
            )
        if self.jwt_secret_key == PLACEHOLDER_JWT_SECRET:
            warnings.append(
                "JWT_SECRET_KEY tiene el valor de ejemplo: cualquiera podría fabricar tokens. "
                "Genera uno con `openssl rand -hex 32`."
            )
        elif len(self.jwt_secret_key) < MIN_JWT_SECRET_LENGTH:
            warnings.append(
                f"JWT_SECRET_KEY es corto (menos de {MIN_JWT_SECRET_LENGTH} caracteres). "
                "Genera uno con `openssl rand -hex 32`."
            )
        return warnings


@lru_cache
def get_settings() -> Settings:
    """Devuelve una única instancia de configuración (cacheada)."""
    return Settings()


settings = get_settings()
