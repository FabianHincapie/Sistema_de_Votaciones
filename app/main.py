"""Punto de entrada de la API: crea la app y registra routers y manejadores de errores."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.security import get_current_user
from app.routers import auth, candidates, voters, votes
from app.services import auth_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Al arrancar: avisa de configuración insegura y crea el usuario administrador inicial."""
    for warning in settings.security_warnings():
        logger.warning(warning)
    if settings.admin_username and settings.admin_password:
        with SessionLocal() as db:
            auth_service.ensure_admin_user(db, settings.admin_username, settings.admin_password)
    yield


app = FastAPI(
    title="Sistema de Votaciones",
    description=(
        "API RESTful para gestionar votantes, candidatos, votos y estadísticas. "
        "Cada votante emite un único voto y un votante no puede ser candidato. "
        "Los endpoints de `/voters`, `/candidates` y `/votes` exigen un token JWT: "
        "usa el botón **Authorize** con tu usuario y contraseña."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

register_exception_handlers(app)

# Públicos: /auth/*, /health y /docs. El resto exige token.
app.include_router(auth.router)
protected = [Depends(get_current_user)]
app.include_router(voters.router, dependencies=protected)
app.include_router(candidates.router, dependencies=protected)
app.include_router(votes.router, dependencies=protected)


@app.get("/health", summary="Estado de la API", tags=["health"])
def health() -> dict[str, str]:
    """Comprueba que la API está en marcha."""
    return {"status": "ok"}
