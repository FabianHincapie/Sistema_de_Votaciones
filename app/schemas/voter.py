"""Esquemas Pydantic del votante."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.identity import normalize_email

Name = Annotated[str, Field(min_length=1, max_length=100)]


class VoterCreate(BaseModel):
    """Datos para registrar un votante."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={"example": {"name": "Ana Pérez", "email": "ana@example.com"}},
    )

    name: Name
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def _limpiar_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="after")
    @classmethod
    def _email_en_minusculas(cls, value: str) -> str:
        return normalize_email(value)


class VoterRead(BaseModel):
    """Votante tal como lo devuelve la API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    has_voted: bool
