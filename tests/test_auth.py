"""Pruebas de autenticación JWT: registro, login, protección de endpoints y seguridad."""

from datetime import timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import PLACEHOLDER_JWT_SECRET, Settings, settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.services import auth_service
from tests.conftest import TEST_PASSWORD, TEST_USERNAME

ENDPOINTS_PROTEGIDOS = [
    ("GET", "/voters"),
    ("POST", "/voters"),
    ("GET", "/voters/1"),
    ("DELETE", "/voters/1"),
    ("GET", "/candidates"),
    ("POST", "/candidates"),
    ("GET", "/candidates/1"),
    ("DELETE", "/candidates/1"),
    ("GET", "/votes"),
    ("POST", "/votes"),
    ("GET", "/votes/statistics"),
]


def registrar(client: TestClient, username: str = "ana", password: str = "clave-segura-1"):
    return client.post("/auth/register", json={"username": username, "password": password})


def pedir_token(client: TestClient, username: str = "ana", password: str = "clave-segura-1"):
    return client.post("/auth/token", data={"username": username, "password": password})


# --- Registro ---------------------------------------------------------------------------------


def test_registro_correcto_no_devuelve_la_contrasena(client: TestClient) -> None:
    response = registrar(client)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "ana"
    assert body["id"] == 1
    assert body["created_at"]
    assert "password" not in body
    assert "hashed_password" not in body
    assert "clave-segura-1" not in response.text


def test_la_contrasena_se_guarda_con_hash_bcrypt(client: TestClient, db: Session) -> None:
    registrar(client, password="clave-segura-1")
    user = db.scalar(select(User).where(User.username == "ana"))
    assert user is not None
    assert user.hashed_password != "clave-segura-1"
    assert user.hashed_password.startswith("$2")
    assert verify_password("clave-segura-1", user.hashed_password)


def test_dos_usuarios_con_la_misma_contrasena_tienen_hashes_distintos(
    client: TestClient, db: Session
) -> None:
    registrar(client, "ana")
    registrar(client, "luis")
    hashes = db.scalars(select(User.hashed_password)).all()
    assert len(set(hashes)) == 2


def test_username_repetido_da_409(client: TestClient) -> None:
    registrar(client, "ana")
    response = registrar(client, "ana", "otra-clave-123")
    assert response.status_code == 409
    assert "detail" in response.json()


def test_username_se_recorta_antes_de_guardar(client: TestClient) -> None:
    assert registrar(client, "  ana  ").json()["username"] == "ana"
    assert registrar(client, "ana").status_code == 409


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"username": "ab", "password": "clave-segura-1"},
        {"username": "a" * 51, "password": "clave-segura-1"},
        {"username": "ana", "password": "corta"},
        {"username": "ana", "password": "x" * 73},
        {"username": "ana", "password": "ñ" * 40},
        {"username": "ana"},
        {"password": "clave-segura-1"},
        {"username": 5, "password": ["x"]},
    ],
)
def test_registro_invalido_da_422(client: TestClient, cuerpo: dict) -> None:
    assert client.post("/auth/register", json=cuerpo).status_code == 422


def test_el_422_no_devuelve_el_valor_enviado(client: TestClient) -> None:
    response = client.post("/auth/register", json={"username": "ana", "password": "zq9"})
    assert response.status_code == 422
    assert "zq9" not in response.text
    assert all("input" not in error for error in response.json()["detail"])


# --- Login ------------------------------------------------------------------------------------


def test_login_correcto_devuelve_token_bearer(client: TestClient) -> None:
    registrar(client)
    response = pedir_token(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_el_token_lleva_sub_y_expiracion_configurada(client: TestClient) -> None:
    registrar(client)
    token = pedir_token(client).json()["access_token"]
    claims = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    assert claims["sub"] == "ana"
    assert claims["exp"] - claims["iat"] == settings.access_token_expire_minutes * 60


def test_login_con_contrasena_o_usuario_incorrectos_da_el_mismo_401(client: TestClient) -> None:
    registrar(client)
    clave_mala = pedir_token(client, "ana", "no-es-la-clave")
    usuario_malo = pedir_token(client, "no-existe", "clave-segura-1")
    assert clave_mala.status_code == usuario_malo.status_code == 401
    assert (
        clave_mala.json() == usuario_malo.json() == {"detail": "Usuario o contraseña incorrectos"}
    )
    assert clave_mala.headers["www-authenticate"] == "Bearer"


def test_login_con_contrasena_de_mas_de_72_bytes_da_401_no_500(client: TestClient) -> None:
    registrar(client)
    assert pedir_token(client, "ana", "x" * 200).status_code == 401


def test_login_sin_datos_da_422(client: TestClient) -> None:
    assert client.post("/auth/token", data={}).status_code == 422


# --- Protección de endpoints -----------------------------------------------------------------


@pytest.mark.parametrize(("metodo", "ruta"), ENDPOINTS_PROTEGIDOS)
def test_sin_token_da_401(client: TestClient, metodo: str, ruta: str) -> None:
    # Cuerpo vacío a propósito: el 401 debe ganarle al 422.
    response = client.request(metodo, ruta, json={} if metodo == "POST" else None)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json() == {"detail": "No autenticado"}


@pytest.mark.parametrize(("metodo", "ruta"), ENDPOINTS_PROTEGIDOS)
def test_token_invalido_da_401(client: TestClient, metodo: str, ruta: str) -> None:
    response = client.request(metodo, ruta, headers={"Authorization": "Bearer esto-no-es-un-jwt"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_con_token_valido_se_puede_usar_la_api(auth_client: TestClient) -> None:
    response = auth_client.post("/voters", json={"name": "Ana", "email": "ana@example.com"})
    assert response.status_code == 201
    assert auth_client.get("/votes/statistics").status_code == 200


def test_endpoints_publicos_no_exigen_token(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    assert registrar(client).status_code == 201
    assert pedir_token(client).status_code == 200


def test_token_expirado_da_401(client: TestClient) -> None:
    registrar(client)
    token = create_access_token("ana", expires_delta=timedelta(minutes=-1))
    response = client.get("/voters", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Token inválido o expirado"}


def test_token_firmado_con_otra_clave_da_401(client: TestClient) -> None:
    registrar(client)
    falso = jwt.encode(
        {"sub": "ana", "exp": 9999999999}, "otra-clave-muy-distinta-de-32-bytes!!", "HS256"
    )
    assert client.get("/voters", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_sin_firma_alg_none_da_401(client: TestClient) -> None:
    registrar(client)
    sin_firma = jwt.encode({"sub": "ana", "exp": 9999999999}, key=None, algorithm="none")
    assert (
        client.get("/voters", headers={"Authorization": f"Bearer {sin_firma}"}).status_code == 401
    )


def test_token_sin_expiracion_da_401(client: TestClient) -> None:
    registrar(client)
    sin_exp = jwt.encode({"sub": "ana"}, settings.jwt_secret_key, settings.jwt_algorithm)
    assert client.get("/voters", headers={"Authorization": f"Bearer {sin_exp}"}).status_code == 401


def test_token_de_un_usuario_que_ya_no_existe_da_401(client: TestClient) -> None:
    token = create_access_token("fantasma")
    assert client.get("/voters", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_esquema_de_autorizacion_distinto_de_bearer_da_401(client: TestClient) -> None:
    registrar(client)
    token = pedir_token(client).json()["access_token"]
    assert client.get("/voters", headers={"Authorization": f"Basic {token}"}).status_code == 401


def test_con_auth_deshabilitada_no_exige_token(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "auth_enabled", False)
    assert client.get("/voters").status_code == 200


def test_swagger_declara_el_esquema_oauth2(client: TestClient) -> None:
    esquemas = client.get("/openapi.json").json()["components"]["securitySchemes"]
    flujo = next(iter(esquemas.values()))["flows"]["password"]
    assert flujo["tokenUrl"] == "/auth/token"


# --- Funciones de seguridad y arranque --------------------------------------------------------


def test_hash_y_verificacion_de_contrasenas() -> None:
    hashed = hash_password("clave-segura-1")
    assert hashed != "clave-segura-1"
    assert verify_password("clave-segura-1", hashed)
    assert not verify_password("otra", hashed)
    assert not verify_password("x" * 200, hashed)


def test_el_costo_de_bcrypt_por_defecto_es_12() -> None:
    assert Settings(jwt_secret_key="a" * 40, _env_file=None).bcrypt_rounds == 12


def test_el_hash_usa_el_costo_configurado(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "bcrypt_rounds", 5)
    assert hash_password("clave-segura-1").startswith("$2b$05$")


def test_admin_inicial_se_crea_una_sola_vez(client: TestClient, db: Session) -> None:
    assert auth_service.ensure_admin_user(db, "admin", "admin1234") is True
    assert auth_service.ensure_admin_user(db, "admin", "admin1234") is False
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert pedir_token(client, "admin", "admin1234").status_code == 200


def test_usuario_de_pruebas_de_los_fixtures_coincide(auth_client: TestClient) -> None:
    assert TEST_USERNAME and TEST_PASSWORD
    assert auth_client.headers["Authorization"].startswith("Bearer ")


def test_la_clave_jwt_es_obligatoria(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValueError):
        Settings(_env_file=None)


def test_avisos_de_configuracion_insegura() -> None:
    base = {"_env_file": None}
    ejemplo = Settings(jwt_secret_key=PLACEHOLDER_JWT_SECRET, **base).security_warnings()
    corto = Settings(jwt_secret_key="corta", **base).security_warnings()
    sin_auth = Settings(jwt_secret_key="a" * 40, auth_enabled=False, **base).security_warnings()
    seguro = Settings(jwt_secret_key="a" * 40, **base).security_warnings()
    assert any("valor de ejemplo" in w for w in ejemplo)
    assert any("corto" in w for w in corto)
    assert any("AUTH_ENABLED=false" in w for w in sin_auth)
    assert seguro == []
