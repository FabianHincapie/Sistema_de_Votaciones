"""Acceso a datos de candidatos. No hace commit ni aplica reglas de negocio."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


def get_by_email(db: Session, email: str) -> Candidate | None:
    return db.scalar(select(Candidate).where(Candidate.email == email))
