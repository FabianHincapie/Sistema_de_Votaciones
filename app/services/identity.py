"""Regla "un votante no puede ser candidato y viceversa", aislada en un solo lugar.

Hoy se compara por email (ya normalizado por los esquemas). Si se quitara
`Candidate.email` (Plan B), solo habría que cambiar este archivo para comparar
por nombre normalizado.
"""

from sqlalchemy.orm import Session

from app.repositories import candidate_repository, voter_repository


def email_belongs_to_candidate(db: Session, email: str) -> bool:
    return candidate_repository.get_by_email(db, email) is not None


def email_belongs_to_voter(db: Session, email: str) -> bool:
    return voter_repository.get_by_email(db, email) is not None
