"""Pruebas de los endpoints de votos."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.vote import Vote


def crear_votante(auth_client: TestClient, email: str = "ana@example.com") -> dict:
    response = auth_client.post("/voters", json={"name": "Votante", "email": email})
    assert response.status_code == 201, response.text
    return response.json()


def crear_candidato(auth_client: TestClient, name: str = "Luis") -> dict:
    response = auth_client.post("/candidates", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def test_voto_correcto(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)

    response = auth_client.post(
        "/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["voter_id"] == votante["id"]
    assert body["candidate_id"] == candidato["id"]
    assert body["id"] == 1
    assert body["created_at"]
    assert auth_client.get(f"/voters/{votante['id']}").json()["has_voted"] is True
    assert auth_client.get(f"/candidates/{candidato['id']}").json()["votes"] == 1


def test_doble_voto_da_409_y_no_cambia_contadores(auth_client: TestClient, db: Session) -> None:
    votante = crear_votante(auth_client)
    luis = crear_candidato(auth_client, "Luis")
    ana = crear_candidato(auth_client, "Ana")
    assert (
        auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": luis["id"]})
    ).status_code == 201

    response = auth_client.post(
        "/votes", json={"voter_id": votante["id"], "candidate_id": ana["id"]}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": f"Voter {votante['id']} has already voted"}
    assert auth_client.get(f"/candidates/{luis['id']}").json()["votes"] == 1
    assert auth_client.get(f"/candidates/{ana['id']}").json()["votes"] == 0
    assert db.scalar(select(func.count()).select_from(Vote)) == 1


def test_votante_inexistente_da_404(auth_client: TestClient) -> None:
    candidato = crear_candidato(auth_client)
    response = auth_client.post("/votes", json={"voter_id": 99, "candidate_id": candidato["id"]})
    assert response.status_code == 404
    assert response.json() == {"detail": "Voter 99 not found"}
    assert auth_client.get(f"/candidates/{candidato['id']}").json()["votes"] == 0


def test_candidato_inexistente_da_404_y_el_votante_no_queda_marcado(
    auth_client: TestClient,
) -> None:
    votante = crear_votante(auth_client)
    response = auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": 99})
    assert response.status_code == 404
    assert response.json() == {"detail": "candidate_id inválido"}
    assert auth_client.get(f"/voters/{votante['id']}").json()["has_voted"] is False


def test_tras_un_error_el_votante_aun_puede_votar(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    assert (
        auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": 99}).status_code
        == 404
    )
    response = auth_client.post(
        "/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]}
    )
    assert response.status_code == 201


def test_cuerpo_invalido_da_422(auth_client: TestClient) -> None:
    assert auth_client.post("/votes", json={}).status_code == 422
    assert auth_client.post("/votes", json={"voter_id": "x", "candidate_id": 1}).status_code == 422
    assert auth_client.post("/votes", json={"voter_id": 1}).status_code == 422


def test_listar_votos(auth_client: TestClient) -> None:
    candidato = crear_candidato(auth_client)
    for i in range(2):
        votante = crear_votante(auth_client, f"v{i}@example.com")
        auth_client.post(
            "/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]}
        )

    response = auth_client.get("/votes")

    assert response.status_code == 200
    body = response.json()
    assert [v["id"] for v in body] == [1, 2]
    assert {v["candidate_id"] for v in body} == {candidato["id"]}


def test_listar_votos_vacio(auth_client: TestClient) -> None:
    response = auth_client.get("/votes")
    assert response.status_code == 200
    assert response.json() == []


def test_votos_simultaneos_del_mismo_votante_solo_cuenta_uno(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    cuerpo = {"voter_id": votante["id"], "candidate_id": candidato["id"]}

    with ThreadPoolExecutor(max_workers=5) as pool:
        codigos = list(
            pool.map(lambda _: auth_client.post("/votes", json=cuerpo).status_code, range(5))
        )

    assert sorted(codigos) == [201, 409, 409, 409, 409]
    assert auth_client.get(f"/candidates/{candidato['id']}").json()["votes"] == 1


def test_eliminar_votante_que_ya_voto_da_409(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]})

    response = auth_client.delete(f"/voters/{votante['id']}")

    assert response.status_code == 409
    assert response.json() == {
        "detail": f"Voter {votante['id']} has already voted and cannot be deleted"
    }
    assert auth_client.get(f"/voters/{votante['id']}").status_code == 200
    assert auth_client.get("/votes/statistics").json()["total_votes"] == 1


def test_eliminar_candidato_con_votos_da_409(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]})

    response = auth_client.delete(f"/candidates/{candidato['id']}")

    assert response.status_code == 409
    assert response.json() == {
        "detail": f"Candidate {candidato['id']} has votes and cannot be deleted"
    }
    assert auth_client.get(f"/candidates/{candidato['id']}").json()["votes"] == 1


def test_se_puede_eliminar_votante_sin_voto_y_candidato_sin_votos(auth_client: TestClient) -> None:
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    assert auth_client.delete(f"/voters/{votante['id']}").status_code == 204
    assert auth_client.delete(f"/candidates/{candidato['id']}").status_code == 204


def test_borrar_el_votante_que_voto_no_deja_datos_huerfanos(auth_client: TestClient) -> None:
    """Tras el 409, el voto, el contador y la marca has_voted siguen intactos."""
    votante = crear_votante(auth_client)
    candidato = crear_candidato(auth_client)
    auth_client.post("/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]})
    auth_client.delete(f"/voters/{votante['id']}")
    auth_client.delete(f"/candidates/{candidato['id']}")

    assert len(auth_client.get("/votes").json()) == 1
    assert auth_client.get(f"/voters/{votante['id']}").json()["has_voted"] is True
    assert auth_client.get(f"/candidates/{candidato['id']}").json()["votes"] == 1
