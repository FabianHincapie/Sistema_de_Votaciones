"""Contraseñas (bcrypt), tokens JWT (PyJWT) y la dependencia `get_current_user`."""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.models.user import User
from app.repositories import user_repository

# `auto_error=False`: el 401 lo lanzamos nosotros para poder desactivar la auth con AUTH_ENABLED.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)

# Hash de una contraseña inventada: se compara cuando el usuario no existe, para que el
# tiempo de respuesta no revele qué usuarios están registrados.
_DUMMY_HASH = bcrypt.hashpw(b"contrasena-inventada", bcrypt.gensalt()).decode()


def hash_password(password: str) -> str:
    """Devuelve el hash bcrypt de la contraseña (con sal incluida)."""
    salt = bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    return bcrypt.hashpw(password.encode(), salt).decode()


def verify_password(password: str, hashed_password: str) -> bool:
    """Comprueba la contraseña contra su hash. Una entrada inválida cuenta como "no coincide"."""
    try:
        return bcrypt.checkpw(password.encode(), hashed_password.encode())
    except ValueError:
        # Por ejemplo, contraseñas de más de 72 bytes: no deben provocar un 500.
        return False


def verify_dummy_password(password: str) -> None:
    """Gasta el mismo tiempo que una verificación real; el resultado se descarta."""
    verify_password(password, _DUMMY_HASH)


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    """Crea un JWT firmado con `sub` = username y `exp` (por defecto, 60 minutos)."""
    now = datetime.now(UTC)
    expires = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    claims = {"sub": subject, "iat": now, "exp": now + expires}
    return jwt.encode(claims, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    """Devuelve el username del token, o None si es inválido, está mal firmado o expiró."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            # Se fija el algoritmo: nunca se confía en el que declara la cabecera del token.
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        return None
    return claims["sub"]


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Exige un token válido y devuelve el usuario. Con AUTH_ENABLED=false no exige nada."""
    if not settings.auth_enabled:
        return None
    if token is None:
        raise UnauthorizedError("No autenticado")
    username = decode_access_token(token)
    user = user_repository.get_by_username(db, username) if username else None
    if user is None:
        raise UnauthorizedError("Token inválido o expirado")
    return user
