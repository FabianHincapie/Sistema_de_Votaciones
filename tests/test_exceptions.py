"""Pruebas de las excepciones de dominio y sus manejadores."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import ConflictError, NotFoundError, register_exception_handlers
from app.main import app as main_app


def _crear_app_de_prueba() -> FastAPI:
    """App mínima cuyas rutas lanzan errores de dominio, como lo haría un servicio."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/no-existe")
    def no_existe() -> None:
        raise NotFoundError("Voter 7 not found")

    @app.get("/falla")
    def falla() -> None:
        raise RuntimeError("password=secreto-interno en la consulta SQL")

    @app.get("/conflicto")
    def conflicto() -> None:
        raise ConflictError("Voter 7 has already voted")

    return app


def test_not_found_devuelve_404_con_detail() -> None:
    response = TestClient(_crear_app_de_prueba()).get("/no-existe")
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 7 not found"}


def test_conflict_devuelve_409_con_detail() -> None:
    response = TestClient(_crear_app_de_prueba()).get("/conflicto")
    assert response.status_code == 409
    assert response.json() == {"detail": "Voter 7 has already voted"}


def test_error_inesperado_devuelve_500_generico_sin_detalles_internos() -> None:
    client = TestClient(_crear_app_de_prueba(), raise_server_exceptions=False)
    response = client.get("/falla")
    assert response.status_code == 500
    assert response.json() == {"detail": "Error interno del servidor"}
    assert "secreto" not in response.text


def test_app_principal_tiene_los_manejadores_registrados() -> None:
    assert NotFoundError in main_app.exception_handlers
    assert ConflictError in main_app.exception_handlers
