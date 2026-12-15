"""Esquemas Pydantic del votante."""

from pydantic import BaseModel, ConfigDict

from app.schemas.common import NormalizedEmail, PersonName


class VoterCreate(BaseModel):
    """Datos para registrar un votante."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={"example": {"name": "Ana Pérez", "email": "ana@example.com"}},
    )

    name: PersonName
    email: NormalizedEmail


class VoterRead(BaseModel):
    """Votante tal como lo devuelve la API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    has_voted: bool
