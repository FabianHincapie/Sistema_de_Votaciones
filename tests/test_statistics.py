"""Pruebas de GET /votes/statistics."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.vote import Vote


def crear_candidato(auth_client: TestClient, name: str, party: str | None = None) -> dict:
    response = auth_client.post("/candidates", json={"name": name, "party": party})
    assert response.status_code == 201, response.text
    return response.json()


def votar(auth_client: TestClient, candidato: dict, email: str) -> None:
    votante = auth_client.post("/voters", json={"name": "Votante", "email": email}).json()
    response = auth_client.post(
        "/votes", json={"voter_id": votante["id"], "candidate_id": candidato["id"]}
    )
    assert response.status_code == 201, response.text


def test_sin_datos(auth_client: TestClient) -> None:
    response = auth_client.get("/votes/statistics")
    assert response.status_code == 200
    assert response.json() == {
        "total_votes": 0,
        "total_voters": 0,
        "voters_who_voted": 0,
        "candidates": [],
    }


def test_sin_votos_los_porcentajes_son_cero_sin_error(auth_client: TestClient) -> None:
    crear_candidato(auth_client, "Ana")
    crear_candidato(auth_client, "Luis")
    auth_client.post("/voters", json={"name": "V", "email": "v@example.com"})

    response = auth_client.get("/votes/statistics")

    assert response.status_code == 200
    body = response.json()
    assert (body["total_votes"], body["total_voters"], body["voters_who_voted"]) == (0, 1, 0)
    assert [c["percentage"] for c in body["candidates"]] == [0.0, 0.0]
    assert [c["votes"] for c in body["candidates"]] == [0, 0]


def test_con_varios_votos(auth_client: TestClient) -> None:
    ana = crear_candidato(auth_client, "Ana", "Verde")
    luis = crear_candidato(auth_client, "Luis")
    for i in range(3):
        votar(auth_client, ana, f"a{i}@example.com")
    votar(auth_client, luis, "l0@example.com")
    auth_client.post("/voters", json={"name": "Sin voto", "email": "nv@example.com"})

    body = auth_client.get("/votes/statistics").json()

    assert (body["total_votes"], body["total_voters"], body["voters_who_voted"]) == (4, 5, 4)
    assert body["candidates"] == [
        {
            "candidate_id": ana["id"],
            "name": "Ana",
            "party": "Verde",
            "votes": 3,
            "percentage": 75.0,
        },
        {"candidate_id": luis["id"], "name": "Luis", "party": None, "votes": 1, "percentage": 25.0},
    ]
    assert sum(c["percentage"] for c in body["candidates"]) == pytest.approx(100, abs=0.05)


def test_porcentaje_redondeado_a_dos_decimales(auth_client: TestClient) -> None:
    candidatos = [crear_candidato(auth_client, n) for n in ("A", "B", "C")]
    for i, candidato in enumerate(candidatos):
        votar(auth_client, candidato, f"v{i}@example.com")

    body = auth_client.get("/votes/statistics").json()

    assert [c["percentage"] for c in body["candidates"]] == [33.33, 33.33, 33.33]


def test_candidato_con_cero_votos_aparece(auth_client: TestClient) -> None:
    ana = crear_candidato(auth_client, "Ana")
    crear_candidato(auth_client, "Luis")
    votar(auth_client, ana, "a@example.com")

    body = auth_client.get("/votes/statistics").json()

    assert [(c["name"], c["votes"], c["percentage"]) for c in body["candidates"]] == [
        ("Ana", 1, 100.0),
        ("Luis", 0, 0.0),
    ]


def test_orden_por_votos_desc_y_luego_nombre(auth_client: TestClient) -> None:
    zeta = crear_candidato(auth_client, "Zeta")
    beta = crear_candidato(auth_client, "Beta")
    crear_candidato(auth_client, "Alfa")
    crear_candidato(auth_client, "Gamma")
    votar(auth_client, zeta, "1@example.com")
    votar(auth_client, beta, "2@example.com")
    votar(auth_client, beta, "3@example.com")

    body = auth_client.get("/votes/statistics").json()

    assert [c["name"] for c in body["candidates"]] == ["Beta", "Zeta", "Alfa", "Gamma"]


def test_contador_desnormalizado_coincide_con_la_tabla_votes(
    auth_client: TestClient, db: Session
) -> None:
    ana = crear_candidato(auth_client, "Ana")
    luis = crear_candidato(auth_client, "Luis")
    for i in range(3):
        votar(auth_client, ana, f"a{i}@example.com")
    votar(auth_client, luis, "l@example.com")

    body = auth_client.get("/votes/statistics").json()
    por_estadisticas = {c["candidate_id"]: c["votes"] for c in body["candidates"]}
    por_campo = {c.id: c.votes for c in db.scalars(select(Candidate)).all()}
    filas = db.execute(select(Vote.candidate_id, func.count()).group_by(Vote.candidate_id)).all()
    por_tabla = {candidate_id: total for candidate_id, total in filas}

    assert por_estadisticas == por_campo == por_tabla == {ana["id"]: 3, luis["id"]: 1}


def test_estadisticas_se_calculan_desde_la_tabla_votes(
    auth_client: TestClient, db: Session
) -> None:
    """Si el campo desnormalizado se desfasara, las estadísticas siguen la tabla `votes`."""
    ana = crear_candidato(auth_client, "Ana")
    votar(auth_client, ana, "a@example.com")
    candidato = db.get(Candidate, ana["id"])
    candidato.votes = 99
    db.commit()

    body = auth_client.get("/votes/statistics").json()

    assert body["candidates"][0]["votes"] == 1
