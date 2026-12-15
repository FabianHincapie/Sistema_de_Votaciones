"""Endpoints HTTP de autenticación. Públicos: no exigen token."""

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.user import Token, UserCreate, UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un usuario",
    responses={409: {"description": "El nombre de usuario ya está registrado"}},
)
def register(data: UserCreate, db: Session = Depends(get_db)):
    return auth_service.register_user(db, data)


@router.post(
    "/token",
    response_model=Token,
    summary="Obtener un token de acceso",
    responses={401: {"description": "Usuario o contraseña incorrectos"}},
)
def token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Recibe `username` y `password` como formulario y devuelve un JWT (`Bearer`)."""
    return auth_service.login(db, form.username, form.password)
