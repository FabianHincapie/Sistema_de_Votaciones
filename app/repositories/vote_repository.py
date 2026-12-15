"""Acceso a datos de votos. No hace commit ni aplica reglas de negocio."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vote import Vote


def add(db: Session, vote: Vote) -> Vote:
    db.add(vote)
    db.flush()
    return vote


def list_all(db: Session) -> list[Vote]:
    return list(db.scalars(select(Vote).order_by(Vote.id)).all())
