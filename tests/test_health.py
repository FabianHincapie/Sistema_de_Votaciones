"""Pruebas del endpoint de salud."""

from fastapi.testclient import TestClient

from app.main import app


def test_health_devuelve_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_docs_disponible() -> None:
    client = TestClient(app)
    assert client.get("/docs").status_code == 200
