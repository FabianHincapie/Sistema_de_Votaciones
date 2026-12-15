"""Excepciones de dominio y su traducción a respuestas HTTP.

Los servicios lanzan estas excepciones (nunca `HTTPException`); aquí se
convierten en respuestas con el formato uniforme `{"detail": "mensaje"}`.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base de los errores de negocio. Lleva un mensaje legible para el cliente."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFoundError(DomainError):
    """El recurso solicitado no existe (404)."""


class ConflictError(DomainError):
    """La operación choca con el estado actual de los datos (409)."""


async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": exc.detail})


async def conflict_handler(request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": exc.detail})


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Error inesperado: mensaje genérico al cliente; la traza queda solo en el log del servidor."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Error interno del servidor"},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los manejadores de excepciones de dominio y el de errores inesperados."""
    app.add_exception_handler(NotFoundError, not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ConflictError, conflict_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
