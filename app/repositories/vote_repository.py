"""Acceso a datos de votos. No hace commit ni aplica reglas de negocio."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.vote import Vote


def add(db: Session, vote: Vote) -> Vote:
    db.add(vote)
    db.flush()
    return vote


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Vote)) or 0


def count_distinct_voters(db: Session) -> int:
    """Votantes distintos que aparecen en la tabla `votes`."""
    return db.scalar(select(func.count(func.distinct(Vote.voter_id)))) or 0


def count_by_candidate(db: Session) -> list[tuple[Candidate, int]]:
    """Votos por candidato contados en `votes` (LEFT JOIN: incluye candidatos con 0 votos).

    Ordenado por votos descendente y luego por nombre.
    """
    votes_count = func.count(Vote.id)
    rows = db.execute(
        select(Candidate, votes_count)
        .outerjoin(Vote, Vote.candidate_id == Candidate.id)
        .group_by(Candidate.id)
        .order_by(votes_count.desc(), Candidate.name, Candidate.id)
    ).all()
    return [(candidate, total) for candidate, total in rows]


def list_all(db: Session) -> list[Vote]:
    return list(db.scalars(select(Vote).order_by(Vote.id)).all())
