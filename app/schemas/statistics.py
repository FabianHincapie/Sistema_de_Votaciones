"""Esquemas de las estadísticas de la votación."""

from pydantic import BaseModel, ConfigDict


class CandidateStatistics(BaseModel):
    """Resultado de un candidato."""

    candidate_id: int
    name: str
    party: str | None
    votes: int
    percentage: float


class Statistics(BaseModel):
    """Resumen de la votación. Los conteos salen de la tabla `votes`."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "total_votes": 10,
                "total_voters": 15,
                "voters_who_voted": 10,
                "candidates": [
                    {
                        "candidate_id": 1,
                        "name": "Ana",
                        "party": "Verde",
                        "votes": 6,
                        "percentage": 60.0,
                    },
                    {
                        "candidate_id": 2,
                        "name": "Luis",
                        "party": None,
                        "votes": 4,
                        "percentage": 40.0,
                    },
                ],
            }
        }
    )

    total_votes: int
    total_voters: int
    voters_who_voted: int
    candidates: list[CandidateStatistics]
