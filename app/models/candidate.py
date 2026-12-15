"""Modelo del candidato."""

from sqlalchemy import CheckConstraint, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Candidate(Base):
    """Candidato que recibe votos. El email es opcional pero único cuando existe."""

    __tablename__ = "candidates"
    __table_args__ = (CheckConstraint("votes >= 0", name="ck_candidates_votes_non_negative"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    party: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255), unique=True)
    votes: Mapped[int] = mapped_column(default=0, server_default=text("0"))
