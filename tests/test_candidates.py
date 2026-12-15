"""Pruebas de los endpoints de candidatos."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.voter import Voter


def crear_candidato(auth_client: TestClient, **campos: object) -> dict:
    cuerpo = {"name": "Luis", "party": "Verde", "email": "luis@example.com", **campos}
    response = auth_client.post("/candidates", json=cuerpo)
    assert response.status_code == 201, response.text
    return response.json()


def test_crear_candidato(auth_client: TestClient) -> None:
    response = auth_client.post(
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


def test_crear_candidato_sin_email_ni_partido(auth_client: TestClient) -> None:
    response = auth_client.post("/candidates", json={"name": "Ana"})
    assert response.status_code == 201
    assert response.json()["email"] is None
    assert response.json()["party"] is None


def test_crear_candidato_normaliza_campos(auth_client: TestClient) -> None:
    response = auth_client.post(
        "/candidates", json={"name": "  Luis ", "party": "   ", "email": " Luis@Example.COM "}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Luis"
    assert body["party"] is None
    assert body["email"] == "luis@example.com"


def test_varios_candidatos_sin_email_son_validos(auth_client: TestClient) -> None:
    assert auth_client.post("/candidates", json={"name": "A"}).status_code == 201
    assert auth_client.post("/candidates", json={"name": "B"}).status_code == 201


def test_listar_candidatos(auth_client: TestClient) -> None:
    crear_candidato(auth_client, name="Ana", email="ana@example.com")
    crear_candidato(auth_client, name="Luis", email="luis@example.com")
    response = auth_client.get("/candidates")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [c["name"] for c in body["items"]] == ["Ana", "Luis"]
    assert (body["page"], body["size"], body["pages"]) == (1, 20, 1)


def test_obtener_candidato(auth_client: TestClient) -> None:
    candidato = crear_candidato(auth_client)
    response = auth_client.get(f"/candidates/{candidato['id']}")
    assert response.status_code == 200
    assert response.json() == candidato


def test_obtener_candidato_inexistente_da_404(auth_client: TestClient) -> None:
    response = auth_client.get("/candidates/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Candidate 7 not found"}


def test_eliminar_candidato(auth_client: TestClient) -> None:
    candidato = crear_candidato(auth_client)
    response = auth_client.delete(f"/candidates/{candidato['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert auth_client.get(f"/candidates/{candidato['id']}").status_code == 404


def test_eliminar_candidato_inexistente_da_404(auth_client: TestClient) -> None:
    response = auth_client.delete("/candidates/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Candidate 7 not found"}


def test_email_repetido_da_409(auth_client: TestClient) -> None:
    crear_candidato(auth_client, email="luis@example.com")
    response = auth_client.post("/candidates", json={"name": "Otro", "email": "LUIS@example.com"})
    assert response.status_code == 409
    assert "detail" in response.json()


def test_email_de_votante_da_409(auth_client: TestClient, db: Session) -> None:
    db.add(Voter(name="Ana", email="ana@example.com"))
    db.commit()
    response = auth_client.post("/candidates", json={"name": "Ana", "email": "Ana@Example.com"})
    assert response.status_code == 409
    assert response.json() == {"detail": "Un votante no puede registrarse como candidato"}


def test_regla_votante_candidato_en_ambas_direcciones(auth_client: TestClient) -> None:
    votante = {"name": "Ana", "email": "ana@example.com"}
    assert auth_client.post("/voters", json=votante).status_code == 201
    assert auth_client.post("/candidates", json=votante).status_code == 409

    crear_candidato(auth_client, email="luis@example.com")
    otro = {"name": "Luis", "email": "luis@example.com"}
    assert auth_client.post("/voters", json=otro).status_code == 409


def test_email_invalido_da_422(auth_client: TestClient) -> None:
    response = auth_client.post("/candidates", json={"name": "Luis", "email": "no-es-un-email"})
    assert response.status_code == 422


def test_nombre_vacio_da_422(auth_client: TestClient) -> None:
    for name in ("", "   "):
        assert auth_client.post("/candidates", json={"name": name}).status_code == 422


def test_campos_demasiado_largos_dan_422(auth_client: TestClient) -> None:
    assert auth_client.post("/candidates", json={"name": "a" * 101}).status_code == 422
    assert (
        auth_client.post("/candidates", json={"name": "Luis", "party": "p" * 101}).status_code
        == 422
    )


def test_tipos_invalidos_dan_422(auth_client: TestClient) -> None:
    response = auth_client.post("/candidates", json={"name": 123, "party": ["x"], "email": 5})
    assert response.status_code == 422


def test_paginacion_de_candidatos(auth_client: TestClient) -> None:
    for i in range(5):
        crear_candidato(auth_client, name=f"Candidato {i}", email=f"c{i}@example.com")

    pagina_2 = auth_client.get("/candidates", params={"page": 2, "size": 2}).json()

    metadatos = {k: pagina_2[k] for k in ("total", "page", "size", "pages")}
    assert metadatos == {"total": 5, "page": 2, "size": 2, "pages": 3}
    assert [c["id"] for c in pagina_2["items"]] == [3, 4]


def test_paginacion_invalida_de_candidatos_da_422(auth_client: TestClient) -> None:
    for params in ({"page": 0}, {"size": 0}, {"size": 101}):
        assert auth_client.get("/candidates", params=params).status_code == 422


def test_filtro_de_candidatos_por_nombre_y_partido(auth_client: TestClient) -> None:
    crear_candidato(auth_client, name="Ana Ruiz", party="Partido Verde", email="a@example.com")
    crear_candidato(auth_client, name="Luis Ruiz", party="Partido Azul", email="l@example.com")
    crear_candidato(auth_client, name="Marta Solo", party=None, email="m@example.com")

    por_nombre = auth_client.get("/candidates", params={"name": "RUIZ"}).json()
    por_partido = auth_client.get("/candidates", params={"party": "verde"}).json()
    combinado = auth_client.get("/candidates", params={"name": "ruiz", "party": "azul"}).json()

    assert [c["name"] for c in por_nombre["items"]] == ["Ana Ruiz", "Luis Ruiz"]
    assert [c["name"] for c in por_partido["items"]] == ["Ana Ruiz"]
    assert [c["name"] for c in combinado["items"]] == ["Luis Ruiz"]
    assert (por_nombre["total"], por_partido["total"], combinado["total"]) == (2, 1, 1)


def test_filtro_de_candidatos_sin_resultados(auth_client: TestClient) -> None:
    crear_candidato(auth_client, name="Ana")
    body = auth_client.get("/candidates", params={"party": "inexistente"}).json()
    assert body["items"] == []
    assert body["total"] == 0
