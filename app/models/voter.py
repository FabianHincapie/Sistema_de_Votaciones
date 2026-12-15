"""Modelo del votante."""

from sqlalchemy import Boolean, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Voter(Base):
    """Persona habilitada para votar una sola vez."""

    __tablename__ = "voters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    has_voted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
