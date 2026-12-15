"""Reglas de negocio de los votantes."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.voter import Voter
from app.repositories import voter_repository
from app.schemas.page import Page
from app.schemas.voter import VoterCreate, VoterRead
from app.services import identity


def create_voter(db: Session, data: VoterCreate) -> Voter:
    """Registra un votante: email único y distinto al de cualquier candidato."""
    # El esquema ya normaliza el email (minúsculas, sin espacios).
    email = data.email
    if voter_repository.get_by_email(db, email):
        raise ConflictError("Ya existe un votante con ese email")
    if identity.email_belongs_to_candidate(db, email):
        raise ConflictError("Un candidato no puede registrarse como votante")
    try:
        voter = voter_repository.add(db, Voter(name=data.name, email=email))
        db.commit()
    except IntegrityError:
        # Carrera entre dos peticiones con el mismo email: gana la restricción UNIQUE.
        db.rollback()
        raise ConflictError("Ya existe un votante con ese email") from None
    return voter


def get_voter(db: Session, voter_id: int) -> Voter:
    voter = voter_repository.get(db, voter_id)
    if voter is None:
        raise NotFoundError(f"Voter {voter_id} not found")
    return voter


def list_voters(
    db: Session,
    page: int,
    size: int,
    name: str | None = None,
    email: str | None = None,
    has_voted: bool | None = None,
) -> Page[VoterRead]:
    """Lista votantes paginados. Los filtros de texto se limpian igual que al guardar."""
    voters, total = voter_repository.list_page(
        db,
        offset=(page - 1) * size,
        limit=size,
        name=name.strip() if name else None,
        email=email.strip().lower() if email else None,
        has_voted=has_voted,
    )
    items = [VoterRead.model_validate(v) for v in voters]
    return Page[VoterRead].create(items, total, page, size)


def delete_voter(db: Session, voter_id: int) -> None:
    """Elimina un votante. Si ya votó no se borra: dejaría las estadísticas inconsistentes."""
    voter = get_voter(db, voter_id)
    if voter.has_voted:
        raise ConflictError(f"Voter {voter_id} has already voted and cannot be deleted")
    try:
        voter_repository.delete(db, voter)
        db.commit()
    except IntegrityError:
        # Votó justo ahora, entre la comprobación y el borrado: la FK de `votes` lo impide.
        db.rollback()
        raise ConflictError(f"Voter {voter_id} has already voted and cannot be deleted") from None
