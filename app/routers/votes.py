"""Endpoints HTTP de votos. Solo HTTP: la lógica vive en el servicio."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.statistics import Statistics
from app.schemas.vote import VoteCreate, VoteRead
from app.services import vote_service

router = APIRouter(prefix="/votes", tags=["votes"])


@router.post(
    "",
    response_model=VoteRead,
    status_code=status.HTTP_201_CREATED,
    summary="Emitir un voto",
    responses={
        404: {"description": "El votante o el candidato no existe"},
        409: {"description": "El votante ya votó"},
    },
)
def cast_vote(data: VoteCreate, db: Session = Depends(get_db)):
    return vote_service.cast_vote(db, data)


@router.get("", response_model=list[VoteRead], summary="Listar votos")
def list_votes(db: Session = Depends(get_db)):
    return vote_service.list_votes(db)


# Debe declararse antes de cualquier ruta `/votes/{id}` que llegara a existir.
@router.get(
    "/statistics",
    response_model=Statistics,
    summary="Estadísticas de la votación",
)
def get_statistics(db: Session = Depends(get_db)):
    """Totales y resultado por candidato (votos y porcentaje), calculados desde la tabla `votes`."""
    return vote_service.get_statistics(db)
