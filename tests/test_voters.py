"""Pruebas de los endpoints de votantes."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


def crear_votante(client: TestClient, name: str = "Ana", email: str = "ana@example.com") -> dict:
    response = client.post("/voters", json={"name": name, "email": email})
    assert response.status_code == 201, response.text
    return response.json()


def test_crear_votante(client: TestClient) -> None:
    response = client.post("/voters", json={"name": "Ana", "email": "ana@example.com"})
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Ana",
        "email": "ana@example.com",
        "has_voted": False,
    }


def test_crear_votante_normaliza_email_y_nombre(client: TestClient) -> None:
    response = client.post("/voters", json={"name": "  Ana  ", "email": "  Ana@Example.COM "})
    assert response.status_code == 201
    assert response.json()["email"] == "ana@example.com"
    assert response.json()["name"] == "Ana"


def test_listar_votantes(client: TestClient) -> None:
    crear_votante(client, "Ana", "ana@example.com")
    crear_votante(client, "Luis", "luis@example.com")
    response = client.get("/voters")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [v["name"] for v in body["items"]] == ["Ana", "Luis"]
    assert (body["page"], body["size"], body["pages"]) == (1, 20, 1)


def test_obtener_votante(client: TestClient) -> None:
    voter = crear_votante(client)
    response = client.get(f"/voters/{voter['id']}")
    assert response.status_code == 200
    assert response.json() == voter


def test_obtener_votante_inexistente_da_404(client: TestClient) -> None:
    response = client.get("/voters/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 7 not found"}


def test_eliminar_votante(client: TestClient) -> None:
    voter = crear_votante(client)
    response = client.delete(f"/voters/{voter['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/voters/{voter['id']}").status_code == 404


def test_eliminar_votante_inexistente_da_404(client: TestClient) -> None:
    response = client.delete("/voters/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 7 not found"}


def test_email_repetido_da_409(client: TestClient) -> None:
    crear_votante(client, "Ana", "ana@example.com")
    response = client.post("/voters", json={"name": "Otra", "email": "ANA@example.com"})
    assert response.status_code == 409
    assert "detail" in response.json()


def test_email_de_candidato_da_409(client: TestClient, db: Session) -> None:
    db.add(Candidate(name="Luis", email="luis@example.com"))
    db.commit()
    response = client.post("/voters", json={"name": "Luis", "email": "Luis@Example.com"})
    assert response.status_code == 409
    assert response.json() == {"detail": "Un candidato no puede registrarse como votante"}


def test_email_invalido_da_422(client: TestClient) -> None:
    response = client.post("/voters", json={"name": "Ana", "email": "no-es-un-email"})
    assert response.status_code == 422


def test_nombre_vacio_da_422(client: TestClient) -> None:
    for name in ("", "   "):
        response = client.post("/voters", json={"name": name, "email": "ana@example.com"})
        assert response.status_code == 422


def test_nombre_demasiado_largo_da_422(client: TestClient) -> None:
    response = client.post("/voters", json={"name": "a" * 101, "email": "ana@example.com"})
    assert response.status_code == 422


def test_tipos_invalidos_dan_422(client: TestClient) -> None:
    response = client.post("/voters", json={"name": 123, "email": ["x"]})
    assert response.status_code == 422
