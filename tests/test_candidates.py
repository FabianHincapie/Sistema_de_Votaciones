"""Pruebas de los endpoints de candidatos."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.voter import Voter


def crear_candidato(client: TestClient, **campos: object) -> dict:
    cuerpo = {"name": "Luis", "party": "Verde", "email": "luis@example.com", **campos}
    response = client.post("/candidates", json=cuerpo)
    assert response.status_code == 201, response.text
    return response.json()


def test_crear_candidato(client: TestClient) -> None:
    response = client.post(
        "/candidates", json={"name": "Luis", "party": "Verde", "email": "luis@example.com"}
    )
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Luis",
        "party": "Verde",
        "email": "luis@example.com",
        "votes": 0,
    }


def test_crear_candidato_sin_email_ni_partido(client: TestClient) -> None:
    response = client.post("/candidates", json={"name": "Ana"})
    assert response.status_code == 201
    assert response.json()["email"] is None
    assert response.json()["party"] is None


def test_crear_candidato_normaliza_campos(client: TestClient) -> None:
    response = client.post(
        "/candidates", json={"name": "  Luis ", "party": "   ", "email": " Luis@Example.COM "}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Luis"
    assert body["party"] is None
    assert body["email"] == "luis@example.com"


def test_varios_candidatos_sin_email_son_validos(client: TestClient) -> None:
    assert client.post("/candidates", json={"name": "A"}).status_code == 201
    assert client.post("/candidates", json={"name": "B"}).status_code == 201


def test_listar_candidatos(client: TestClient) -> None:
    crear_candidato(client, name="Ana", email="ana@example.com")
    crear_candidato(client, name="Luis", email="luis@example.com")
    response = client.get("/candidates")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [c["name"] for c in body["items"]] == ["Ana", "Luis"]
    assert (body["page"], body["size"], body["pages"]) == (1, 20, 1)


def test_obtener_candidato(client: TestClient) -> None:
    candidato = crear_candidato(client)
    response = client.get(f"/candidates/{candidato['id']}")
    assert response.status_code == 200
    assert response.json() == candidato


def test_obtener_candidato_inexistente_da_404(client: TestClient) -> None:
    response = client.get("/candidates/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Candidate 7 not found"}


def test_eliminar_candidato(client: TestClient) -> None:
    candidato = crear_candidato(client)
    response = client.delete(f"/candidates/{candidato['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/candidates/{candidato['id']}").status_code == 404


def test_eliminar_candidato_inexistente_da_404(client: TestClient) -> None:
    response = client.delete("/candidates/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Candidate 7 not found"}


def test_email_repetido_da_409(client: TestClient) -> None:
    crear_candidato(client, email="luis@example.com")
    response = client.post("/candidates", json={"name": "Otro", "email": "LUIS@example.com"})
    assert response.status_code == 409
    assert "detail" in response.json()


def test_email_de_votante_da_409(client: TestClient, db: Session) -> None:
    db.add(Voter(name="Ana", email="ana@example.com"))
    db.commit()
    response = client.post("/candidates", json={"name": "Ana", "email": "Ana@Example.com"})
    assert response.status_code == 409
    assert response.json() == {"detail": "Un votante no puede registrarse como candidato"}


def test_regla_votante_candidato_en_ambas_direcciones(client: TestClient) -> None:
    votante = {"name": "Ana", "email": "ana@example.com"}
    assert client.post("/voters", json=votante).status_code == 201
    assert client.post("/candidates", json=votante).status_code == 409

    crear_candidato(client, email="luis@example.com")
    otro = {"name": "Luis", "email": "luis@example.com"}
    assert client.post("/voters", json=otro).status_code == 409


def test_email_invalido_da_422(client: TestClient) -> None:
    response = client.post("/candidates", json={"name": "Luis", "email": "no-es-un-email"})
    assert response.status_code == 422


def test_nombre_vacio_da_422(client: TestClient) -> None:
    for name in ("", "   "):
        assert client.post("/candidates", json={"name": name}).status_code == 422


def test_campos_demasiado_largos_dan_422(client: TestClient) -> None:
    assert client.post("/candidates", json={"name": "a" * 101}).status_code == 422
    assert client.post("/candidates", json={"name": "Luis", "party": "p" * 101}).status_code == 422


def test_tipos_invalidos_dan_422(client: TestClient) -> None:
    response = client.post("/candidates", json={"name": 123, "party": ["x"], "email": 5})
    assert response.status_code == 422
