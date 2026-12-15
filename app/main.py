"""Punto de entrada de la API: crea la app y registra routers y manejadores de errores."""

from fastapi import FastAPI

from app.core.exceptions import register_exception_handlers
from app.routers import candidates, voters, votes

app = FastAPI(
    title="Sistema de Votaciones",
    description=(
        "API RESTful para gestionar votantes, candidatos, votos y estadísticas. "
        "Cada votante emite un único voto y un votante no puede ser candidato."
    ),
    version="0.1.0",
)

register_exception_handlers(app)
app.include_router(voters.router)
app.include_router(candidates.router)
app.include_router(votes.router)


@app.get("/health", summary="Estado de la API", tags=["health"])
def health() -> dict[str, str]:
    """Comprueba que la API está en marcha."""
    return {"status": "ok"}
