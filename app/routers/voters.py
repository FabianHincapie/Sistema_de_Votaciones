"""Endpoints HTTP de votantes. Solo HTTP: la lógica vive en el servicio."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.dependencies import PaginationParams
from app.schemas.page import Page
from app.schemas.voter import VoterCreate, VoterRead
from app.services import voter_service

router = APIRouter(prefix="/voters", tags=["voters"])


@router.post(
    "",
    response_model=VoterRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un votante",
    responses={409: {"description": "Email repetido o email de un candidato"}},
)
def create_voter(data: VoterCreate, db: Session = Depends(get_db)):
    return voter_service.create_voter(db, data)


@router.get("", response_model=Page[VoterRead], summary="Listar votantes")
def list_voters(
    pagination: PaginationParams = Depends(),
    name: str | None = Query(None, description="Nombre que contiene el texto (sin mayúsculas)"),
    email: str | None = Query(None, description="Email exacto"),
    has_voted: bool | None = Query(None, description="Filtra por si ya votó"),
    db: Session = Depends(get_db),
):
    return voter_service.list_voters(
        db, pagination.page, pagination.size, name=name, email=email, has_voted=has_voted
    )


@router.get(
    "/{voter_id}",
    response_model=VoterRead,
    summary="Obtener un votante",
    responses={404: {"description": "El votante no existe"}},
)
def get_voter(voter_id: int, db: Session = Depends(get_db)):
    return voter_service.get_voter(db, voter_id)


@router.delete(
    "/{voter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar un votante",
    responses={
        404: {"description": "El votante no existe"},
        409: {"description": "El votante ya votó y no se puede eliminar"},
    },
)
def delete_voter(voter_id: int, db: Session = Depends(get_db)) -> Response:
    voter_service.delete_voter(db, voter_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
