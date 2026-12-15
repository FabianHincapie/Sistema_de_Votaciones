"""Reglas de negocio de los candidatos."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.candidate import Candidate
from app.repositories import candidate_repository
from app.schemas.candidate import CandidateCreate, CandidateRead
from app.schemas.page import Page
from app.services import identity


def create_candidate(db: Session, data: CandidateCreate) -> Candidate:
    """Registra un candidato. Si trae email, debe ser único y distinto al de cualquier votante.

    Un candidato sin email no se puede cruzar con los votantes y se permite crearlo.
    """
    # El esquema ya normaliza el email (minúsculas, sin espacios).
    email = data.email
    if email:
        if candidate_repository.get_by_email(db, email):
            raise ConflictError("Ya existe un candidato con ese email")
        if identity.email_belongs_to_voter(db, email):
            raise ConflictError("Un votante no puede registrarse como candidato")
    try:
        candidate = candidate_repository.add(
            db, Candidate(name=data.name, party=data.party, email=email)
        )
        db.commit()
    except IntegrityError:
        # Carrera entre dos peticiones con el mismo email: gana la restricción UNIQUE.
        db.rollback()
        raise ConflictError("Ya existe un candidato con ese email") from None
    return candidate


def get_candidate(db: Session, candidate_id: int) -> Candidate:
    candidate = candidate_repository.get(db, candidate_id)
    if candidate is None:
        raise NotFoundError(f"Candidate {candidate_id} not found")
    return candidate


def list_candidates(
    db: Session,
    page: int,
    size: int,
    name: str | None = None,
    party: str | None = None,
) -> Page[CandidateRead]:
    """Lista candidatos paginados, con filtros opcionales por nombre y partido."""
    candidates, total = candidate_repository.list_page(
        db,
        offset=(page - 1) * size,
        limit=size,
        name=name.strip() if name else None,
        party=party.strip() if party else None,
    )
    items = [CandidateRead.model_validate(c) for c in candidates]
    return Page[CandidateRead].create(items, total, page, size)


def delete_candidate(db: Session, candidate_id: int) -> None:
    """Elimina un candidato. Si tiene votos no se borra: dejaría las estadísticas inconsistentes."""
    candidate = get_candidate(db, candidate_id)
    if candidate.votes > 0:
        raise ConflictError(f"Candidate {candidate_id} has votes and cannot be deleted")
    try:
        candidate_repository.delete(db, candidate)
        db.commit()
    except IntegrityError:
        # Recibió un voto justo ahora, entre la comprobación y el borrado: la FK lo impide.
        db.rollback()
        raise ConflictError(f"Candidate {candidate_id} has votes and cannot be deleted") from None
