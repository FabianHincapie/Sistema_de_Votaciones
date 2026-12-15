"""Reglas de negocio de los votos."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.vote import Vote
from app.repositories import candidate_repository, vote_repository, voter_repository
from app.schemas.statistics import CandidateStatistics, Statistics
from app.schemas.vote import VoteCreate


def cast_vote(db: Session, data: VoteCreate) -> Vote:
    """Emite un voto en una sola transacción.

    1. Bloquea la fila del votante (FOR UPDATE); si no existe → 404.
    2. Si ya votó → 409.
    3. Si el candidato no existe → 404.
    4-6. Inserta el voto, marca `has_voted` y suma 1 al candidato (UPDATE atómico).
    7. Commit. Si UNIQUE(voter_id) salta por una carrera → rollback y 409.
    """
    try:
        voter = voter_repository.get_for_update(db, data.voter_id)
        if voter is None:
            raise NotFoundError(f"Voter {data.voter_id} not found")
        if voter.has_voted:
            raise ConflictError(f"Voter {data.voter_id} has already voted")
        if candidate_repository.get(db, data.candidate_id) is None:
            raise NotFoundError("candidate_id inválido")

        vote = vote_repository.add(db, Vote(voter_id=voter.id, candidate_id=data.candidate_id))
        voter.has_voted = True
        candidate_repository.increment_votes(db, data.candidate_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(f"Voter {data.voter_id} has already voted") from None
    except Exception:
        # Cualquier otro fallo (incluidos 404/409 de negocio) deshace todo y libera el bloqueo.
        db.rollback()
        raise
    return vote


def get_statistics(db: Session) -> Statistics:
    """Calcula las estadísticas desde la tabla `votes`, no desde los contadores desnormalizados."""
    total_votes = vote_repository.count(db)
    candidates = [
        CandidateStatistics(
            candidate_id=candidate.id,
            name=candidate.name,
            party=candidate.party,
            votes=votes,
            # Sin votos no se divide: todos en 0.0.
            percentage=round(votes / total_votes * 100, 2) if total_votes else 0.0,
        )
        for candidate, votes in vote_repository.count_by_candidate(db)
    ]
    return Statistics(
        total_votes=total_votes,
        total_voters=voter_repository.count(db),
        voters_who_voted=vote_repository.count_distinct_voters(db),
        candidates=candidates,
    )


def list_votes(db: Session) -> list[Vote]:
    return vote_repository.list_all(db)
