"""Esquemas Pydantic del candidato."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.services.identity import normalize_email


class CandidateCreate(BaseModel):
    """Datos para registrar un candidato. `party` y `email` son opcionales."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {"name": "Luis Gómez", "party": "Verde", "email": "luis@example.com"}
        },
    )

    name: Annotated[str, Field(min_length=1, max_length=100)]
    party: Annotated[str | None, Field(max_length=100)] = None
    email: EmailStr | None = None

    @field_validator("party", mode="after")
    @classmethod
    def _party_vacio_es_nulo(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("email", mode="before")
    @classmethod
    def _limpiar_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("email", mode="after")
    @classmethod
    def _email_en_minusculas(cls, value: str | None) -> str | None:
        return normalize_email(value) if value else None


class CandidateRead(BaseModel):
    """Candidato tal como lo devuelve la API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    party: str | None
    email: str | None
    votes: int
