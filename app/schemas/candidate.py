"""Esquemas Pydantic del candidato."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import NormalizedEmail, PersonName


class CandidateCreate(BaseModel):
    """Datos para registrar un candidato. `party` y `email` son opcionales."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {"name": "Luis Gómez", "party": "Verde", "email": "luis@example.com"}
        },
    )

    name: PersonName
    party: Annotated[str | None, Field(max_length=100)] = None
    email: NormalizedEmail | None = None

    @field_validator("party", mode="after")
    @classmethod
    def _party_vacio_es_nulo(cls, value: str | None) -> str | None:
        return value or None


class CandidateRead(BaseModel):
    """Candidato tal como lo devuelve la API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    party: str | None
    email: str | None
    votes: int
