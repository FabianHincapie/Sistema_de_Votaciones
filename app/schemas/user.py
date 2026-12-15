"""Esquemas Pydantic de autenticación."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

# bcrypt solo usa los primeros 72 bytes; más allá se rechaza para no dar una falsa sensación.
MAX_PASSWORD_BYTES = 72


class UserCreate(BaseModel):
    """Datos para registrar un usuario operador."""

    model_config = ConfigDict(
        json_schema_extra={"example": {"username": "admin", "password": "admin1234"}}
    )

    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=50)]
    # La contraseña no se recorta: los espacios forman parte de ella.
    password: Annotated[str, Field(min_length=8, max_length=MAX_PASSWORD_BYTES)]

    @field_validator("password")
    @classmethod
    def _password_cabe_en_bcrypt(cls, value: str) -> str:
        if len(value.encode()) > MAX_PASSWORD_BYTES:
            raise ValueError(f"La contraseña no puede superar {MAX_PASSWORD_BYTES} bytes")
        return value


class UserRead(BaseModel):
    """Usuario tal como lo devuelve la API (nunca incluye la contraseña)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime


class Token(BaseModel):
    """Respuesta de `POST /auth/token`."""

    access_token: str
    token_type: str = "bearer"
