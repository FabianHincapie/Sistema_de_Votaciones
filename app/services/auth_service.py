"""Reglas de negocio de la autenticación."""

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.models.user import User
from app.repositories import user_repository
from app.schemas.user import Token, UserCreate

logger = logging.getLogger(__name__)

_USERNAME_TAKEN = "El nombre de usuario ya está registrado"


def register_user(db: Session, data: UserCreate) -> User:
    """Registra un usuario con la contraseña guardada como hash bcrypt."""
    if user_repository.get_by_username(db, data.username):
        raise ConflictError(_USERNAME_TAKEN)
    try:
        user = user_repository.add(
            db, User(username=data.username, hashed_password=hash_password(data.password))
        )
        db.commit()
    except IntegrityError:
        # Carrera entre dos registros con el mismo nombre: gana la restricción UNIQUE.
        db.rollback()
        raise ConflictError(_USERNAME_TAKEN) from None
    return user


def login(db: Session, username: str, password: str) -> Token:
    """Valida las credenciales y devuelve un token. El error no dice si falló usuario o clave."""
    user = user_repository.get_by_username(db, username.strip())
    if user is None:
        verify_dummy_password(password)
        raise UnauthorizedError("Usuario o contraseña incorrectos")
    if not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Usuario o contraseña incorrectos")
    return Token(access_token=create_access_token(user.username))


def ensure_admin_user(db: Session, username: str, password: str) -> bool:
    """Crea el usuario administrador inicial si no existe. Devuelve True si lo creó."""
    # Pasa por el esquema para aplicar las mismas reglas que el registro público.
    data = UserCreate(username=username, password=password)
    if user_repository.get_by_username(db, data.username):
        return False
    try:
        register_user(db, data)
    except ConflictError:
        # Otro proceso lo creó a la vez (varias réplicas arrancando): ya existe.
        return False
    logger.info("Usuario administrador '%s' creado", data.username)
    return True
