"""Pruebas de los endpoints de votantes."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.candidate import Candidate


def crear_votante(
    auth_client: TestClient, name: str = "Ana", email: str = "ana@example.com"
) -> dict:
    response = auth_client.post("/voters", json={"name": name, "email": email})
    assert response.status_code == 201, response.text
    return response.json()


def test_crear_votante(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": "Ana", "email": "ana@example.com"})
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "name": "Ana",
        "email": "ana@example.com",
        "has_voted": False,
    }


def test_crear_votante_normaliza_email_y_nombre(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": "  Ana  ", "email": "  Ana@Example.COM "})
    assert response.status_code == 201
    assert response.json()["email"] == "ana@example.com"
    assert response.json()["name"] == "Ana"


def test_listar_votantes(auth_client: TestClient) -> None:
    crear_votante(auth_client, "Ana", "ana@example.com")
    crear_votante(auth_client, "Luis", "luis@example.com")
    response = auth_client.get("/voters")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [v["name"] for v in body["items"]] == ["Ana", "Luis"]
    assert (body["page"], body["size"], body["pages"]) == (1, 20, 1)


def test_obtener_votante(auth_client: TestClient) -> None:
    voter = crear_votante(auth_client)
    response = auth_client.get(f"/voters/{voter['id']}")
    assert response.status_code == 200
    assert response.json() == voter


def test_obtener_votante_inexistente_da_404(auth_client: TestClient) -> None:
    response = auth_client.get("/voters/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 7 not found"}


def test_eliminar_votante(auth_client: TestClient) -> None:
    voter = crear_votante(auth_client)
    response = auth_client.delete(f"/voters/{voter['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert auth_client.get(f"/voters/{voter['id']}").status_code == 404


def test_eliminar_votante_inexistente_da_404(auth_client: TestClient) -> None:
    response = auth_client.delete("/voters/7")
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 7 not found"}


def test_email_repetido_da_409(auth_client: TestClient) -> None:
    crear_votante(auth_client, "Ana", "ana@example.com")
    response = auth_client.post("/voters", json={"name": "Otra", "email": "ANA@example.com"})
    assert response.status_code == 409
    assert "detail" in response.json()


def test_email_de_candidato_da_409(auth_client: TestClient, db: Session) -> None:
    db.add(Candidate(name="Luis", email="luis@example.com"))
    db.commit()
    response = auth_client.post("/voters", json={"name": "Luis", "email": "Luis@Example.com"})
    assert response.status_code == 409
    assert response.json() == {"detail": "Un candidato no puede registrarse como votante"}


def test_email_invalido_da_422(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": "Ana", "email": "no-es-un-email"})
    assert response.status_code == 422


def test_nombre_vacio_da_422(auth_client: TestClient) -> None:
    for name in ("", "   "):
        response = auth_client.post("/voters", json={"name": name, "email": "ana@example.com"})
        assert response.status_code == 422


def test_nombre_demasiado_largo_da_422(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": "a" * 101, "email": "ana@example.com"})
    assert response.status_code == 422


def test_tipos_invalidos_dan_422(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": 123, "email": ["x"]})
    assert response.status_code == 422


def crear_varios_votantes(auth_client: TestClient, cantidad: int) -> None:
    for i in range(cantidad):
        crear_votante(auth_client, f"Votante {i:02d}", f"v{i:02d}@example.com")


def test_paginacion_divide_en_paginas_ordenadas_por_id(auth_client: TestClient) -> None:
    crear_varios_votantes(auth_client, 5)

    pagina_1 = auth_client.get("/voters", params={"page": 1, "size": 2}).json()
    pagina_3 = auth_client.get("/voters", params={"page": 3, "size": 2}).json()

    metadatos = {k: pagina_1[k] for k in ("total", "page", "size", "pages")}
    assert metadatos == {"total": 5, "page": 1, "size": 2, "pages": 3}
    assert [v["id"] for v in pagina_1["items"]] == [1, 2]
    assert [v["id"] for v in pagina_3["items"]] == [5]


def test_pagina_fuera_de_rango_devuelve_items_vacios(auth_client: TestClient) -> None:
    crear_varios_votantes(auth_client, 3)
    body = auth_client.get("/voters", params={"page": 9, "size": 2}).json()
    assert body["items"] == []
    assert (body["total"], body["pages"]) == (3, 2)


def test_listado_vacio(auth_client: TestClient) -> None:
    body = auth_client.get("/voters").json()
    assert body == {"items": [], "total": 0, "page": 1, "size": 20, "pages": 0}


def test_paginacion_invalida_da_422(auth_client: TestClient) -> None:
    for params in ({"page": 0}, {"page": -1}, {"size": 0}, {"size": 101}, {"page": "x"}):
        assert auth_client.get("/voters", params=params).status_code == 422


def test_size_maximo_100_es_valido(auth_client: TestClient) -> None:
    assert auth_client.get("/voters", params={"size": 100}).status_code == 200


def test_filtro_por_nombre_contiene_sin_distinguir_mayusculas(auth_client: TestClient) -> None:
    crear_votante(auth_client, "María López", "maria@example.com")
    crear_votante(auth_client, "Pedro Marín", "pedro@example.com")
    crear_votante(auth_client, "Luis Gómez", "luis@example.com")

    body = auth_client.get("/voters", params={"name": "MAR"}).json()

    assert body["total"] == 2
    assert [v["name"] for v in body["items"]] == ["María López", "Pedro Marín"]


def test_filtro_por_nombre_trata_los_comodines_como_texto(auth_client: TestClient) -> None:
    crear_votante(auth_client, "Ana", "ana@example.com")
    assert auth_client.get("/voters", params={"name": "%"}).json()["total"] == 0
    assert auth_client.get("/voters", params={"name": "_"}).json()["total"] == 0


def test_filtro_por_email_exacto_normalizado(auth_client: TestClient) -> None:
    crear_votante(auth_client, "Ana", "ana@example.com")
    crear_votante(auth_client, "Ana Otra", "ana.otra@example.com")

    body = auth_client.get("/voters", params={"email": " ANA@example.com "}).json()

    assert body["total"] == 1
    assert body["items"][0]["email"] == "ana@example.com"


def test_filtro_por_has_voted(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client, "Votó", "voto@example.com")
    crear_votante(auth_client, "No votó", "novoto@example.com")
    candidato = auth_client.post("/candidates", json={"name": "Luis"}).json()
    auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]})

    votaron = auth_client.get("/voters", params={"has_voted": "true"}).json()
    no_votaron = auth_client.get("/voters", params={"has_voted": "false"}).json()

    assert [v["name"] for v in votaron["items"]] == ["Votó"]
    assert [v["name"] for v in no_votaron["items"]] == ["No votó"]
    assert auth_client.get("/voters", params={"has_voted": "quizas"}).status_code == 422


def test_filtros_combinados_y_total_respeta_el_filtro(auth_client: TestClient) -> None:
    for i in range(4):
        crear_votante(auth_client, f"Carlos {i}", f"c{i}@example.com")
    crear_votante(auth_client, "Diana", "diana@example.com")

    body = auth_client.get(
        "/voters", params={"name": "carlos", "has_voted": "false", "page": 2, "size": 3}
    ).json()

    assert body["total"] == 4
    assert body["pages"] == 2
    assert [v["name"] for v in body["items"]] == ["Carlos 3"]
