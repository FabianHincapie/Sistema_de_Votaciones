"""Endpoints HTTP de candidatos. Solo HTTP: la lógica vive en el servicio."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.candidate import CandidateCreate, CandidateRead
from app.schemas.page import Page
from app.services import candidate_service

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.post(
    "",
    response_model=CandidateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un candidato",
    responses={409: {"description": "Email repetido o email de un votante"}},
)
def create_candidate(data: CandidateCreate, db: Session = Depends(get_db)):
    return candidate_service.create_candidate(db, data)


@router.get("", response_model=Page[CandidateRead], summary="Listar candidatos")
def list_candidates(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(20, ge=1, le=100, description="Elementos por página"),
    db: Session = Depends(get_db),
):
    return candidate_service.list_candidates(db, page, size)


@router.get(
    "/{candidate_id}",
    response_model=CandidateRead,
    summary="Obtener un candidato",
    responses={404: {"description": "El candidato no existe"}},
)
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    return candidate_service.get_candidate(db, candidate_id)


@router.delete(
    "/{candidate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un candidato",
    responses={
        404: {"description": "El candidato no existe"},
        409: {"description": "El candidato tiene votos y no se puede eliminar"},
    },
)
def delete_candidate(candidate_id: int, db: Session = Depends(get_db)) -> Response:
    candidate_service.delete_candidate(db, candidate_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
