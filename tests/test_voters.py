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


def crear_varios_votantes(client: TestClient, cantidad: int) -> None:
    for i in range(cantidad):
        crear_votante(client, f"Votante {i:02d}", f"v{i:02d}@example.com")


def test_paginacion_divide_en_paginas_ordenadas_por_id(client: TestClient) -> None:
    crear_varios_votantes(client, 5)

    pagina_1 = client.get("/voters", params={"page": 1, "size": 2}).json()
    pagina_3 = client.get("/voters", params={"page": 3, "size": 2}).json()

    metadatos = {k: pagina_1[k] for k in ("total", "page", "size", "pages")}
    assert metadatos == {"total": 5, "page": 1, "size": 2, "pages": 3}
    assert [v["id"] for v in pagina_1["items"]] == [1, 2]
    assert [v["id"] for v in pagina_3["items"]] == [5]


def test_pagina_fuera_de_rango_devuelve_items_vacios(client: TestClient) -> None:
    crear_varios_votantes(client, 3)
    body = client.get("/voters", params={"page": 9, "size": 2}).json()
    assert body["items"] == []
    assert (body["total"], body["pages"]) == (3, 2)


def test_listado_vacio(client: TestClient) -> None:
    body = client.get("/voters").json()
    assert body == {"items": [], "total": 0, "page": 1, "size": 20, "pages": 0}


def test_paginacion_invalida_da_422(client: TestClient) -> None:
    for params in ({"page": 0}, {"page": -1}, {"size": 0}, {"size": 101}, {"page": "x"}):
        assert client.get("/voters", params=params).status_code == 422


def test_size_maximo_100_es_valido(client: TestClient) -> None:
    assert client.get("/voters", params={"size": 100}).status_code == 200


def test_filtro_por_nombre_contiene_sin_distinguir_mayusculas(client: TestClient) -> None:
    crear_votante(client, "María López", "maria@example.com")
    crear_votante(client, "Pedro Marín", "pedro@example.com")
    crear_votante(client, "Luis Gómez", "luis@example.com")

    body = client.get("/voters", params={"name": "MAR"}).json()

    assert body["total"] == 2
    assert [v["name"] for v in body["items"]] == ["María López", "Pedro Marín"]


def test_filtro_por_nombre_trata_los_comodines_como_texto(client: TestClient) -> None:
    crear_votante(client, "Ana", "ana@example.com")
    assert client.get("/voters", params={"name": "%"}).json()["total"] == 0
    assert client.get("/voters", params={"name": "_"}).json()["total"] == 0


def test_filtro_por_email_exacto_normalizado(client: TestClient) -> None:
    crear_votante(client, "Ana", "ana@example.com")
    crear_votante(client, "Ana Otra", "ana.otra@example.com")

    body = client.get("/voters", params={"email": " ANA@example.com "}).json()

    assert body["total"] == 1
    assert body["items"][0]["email"] == "ana@example.com"


def test_filtro_por_has_voted(client: TestClient) -> None:
    votante = crear_votante(client, "Votó", "voto@example.com")
    crear_votante(client, "No votó", "novoto@example.com")
    candidato = client.post("/candidates", json={"name": "Luis"}).json()
    client.post("/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]})

    votaron = client.get("/voters", params={"has_voted": "true"}).json()
    no_votaron = client.get("/voters", params={"has_voted": "false"}).json()

    assert [v["name"] for v in votaron["items"]] == ["Votó"]
    assert [v["name"] for v in no_votaron["items"]] == ["No votó"]
    assert client.get("/voters", params={"has_voted": "quizas"}).status_code == 422


def test_filtros_combinados_y_total_respeta_el_filtro(client: TestClient) -> None:
    for i in range(4):
        crear_votante(client, f"Carlos {i}", f"c{i}@example.com")
    crear_votante(client, "Diana", "diana@example.com")

    body = client.get(
        "/voters", params={"name": "carlos", "has_voted": "false", "page": 2, "size": 3}
    ).json()

    assert body["total"] == 4
    assert body["pages"] == 2
    assert [v["name"] for v in body["items"]] == ["Carlos 3"]
