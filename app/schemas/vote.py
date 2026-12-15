"""Esquemas Pydantic del voto."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class VoteCreate(BaseModel):
    """Datos para emitir un voto."""

    model_config = ConfigDict(json_schema_extra={"example": {"voter_id": 1, "candidate_id": 2}})

    voter_id: int
    candidate_id: int


class VoteRead(BaseModel):
    """Voto tal como lo devuelve la API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    voter_id: int
    candidate_id: int
    created_at: datetime
