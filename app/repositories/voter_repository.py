"""Acceso a datos de votantes. No hace commit ni aplica reglas de negocio."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.voter import Voter


def get(db: Session, voter_id: int) -> Voter | None:
    return db.get(Voter, voter_id)


def get_for_update(db: Session, voter_id: int) -> Voter | None:
    """Obtiene el votante bloqueando su fila (`FOR UPDATE`) hasta que termine la transacción."""
    return db.scalar(select(Voter).where(Voter.id == voter_id).with_for_update())


def get_by_email(db: Session, email: str) -> Voter | None:
    return db.scalar(select(Voter).where(Voter.email == email))


def list_page(
    db: Session,
    offset: int,
    limit: int,
    name: str | None = None,
    email: str | None = None,
    has_voted: bool | None = None,
) -> tuple[list[Voter], int]:
    """Devuelve (votantes de la página ordenados por id, total que cumple los filtros).

    `name` busca por contenido sin distinguir mayúsculas; `email` es exacto.
    """
    conditions = []
    if name:
        conditions.append(Voter.name.icontains(name, autoescape=True))
    if email:
        conditions.append(Voter.email == email)
    if has_voted is not None:
        conditions.append(Voter.has_voted == has_voted)

    total = db.scalar(select(func.count()).select_from(Voter).where(*conditions)) or 0
    query = select(Voter).where(*conditions).order_by(Voter.id).offset(offset).limit(limit)
    return list(db.scalars(query).all()), total


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Voter)) or 0


def add(db: Session, voter: Voter) -> Voter:
    db.add(voter)
    db.flush()
    return voter


def delete(db: Session, voter: Voter) -> None:
    db.delete(voter)
    db.flush()
