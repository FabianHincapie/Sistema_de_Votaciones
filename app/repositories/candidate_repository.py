"""Acceso a datos de candidatos. No hace commit ni aplica reglas de negocio."""

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


def get(db: Session, candidate_id: int) -> Candidate | None:
    return db.get(Candidate, candidate_id)


def get_by_email(db: Session, email: str) -> Candidate | None:
    return db.scalar(select(Candidate).where(Candidate.email == email))


def list_page(db: Session, offset: int, limit: int) -> tuple[list[Candidate], int]:
    """Devuelve (candidatos de la página ordenados por id, total de candidatos)."""
    total = db.scalar(select(func.count()).select_from(Candidate)) or 0
    items = db.scalars(select(Candidate).order_by(Candidate.id).offset(offset).limit(limit)).all()
    return list(items), total


def add(db: Session, candidate: Candidate) -> Candidate:
    db.add(candidate)
    db.flush()
    return candidate


def increment_votes(db: Session, candidate_id: int) -> None:
    """Suma 1 al contador con un UPDATE atómico en SQL (sin leer-sumar-escribir en Python)."""
    db.execute(
        update(Candidate).where(Candidate.id == candidate_id).values(votes=Candidate.votes + 1)
    )


def delete(db: Session, candidate: Candidate) -> None:
    db.delete(candidate)
    db.flush()
