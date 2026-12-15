"""Fixtures compartidas: BD PostgreSQL de pruebas, sesión y clientes HTTP."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app import models  # noqa: F401  (registra los modelos en Base.metadata)
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app

TEST_USERNAME = "tester"
TEST_PASSWORD = "clave-de-pruebas-123"


@pytest.fixture(autouse=True)
def bcrypt_rapido(monkeypatch: pytest.MonkeyPatch) -> None:
    """Baja el costo de bcrypt en las pruebas; en producción se usa BCRYPT_ROUNDS (12)."""
    monkeypatch.setattr(settings, "bcrypt_rounds", 4)


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Motor contra la BD de pruebas (PostgreSQL real, no SQLite)."""
    engine = create_engine(settings.test_database_url, pool_pre_ping=True)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def limpiar_tablas(test_engine: Engine) -> Generator[None, None, None]:
    """Vacía todas las tablas después de cada prueba y reinicia los ids."""
    yield
    tablas = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    with test_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(test_engine: Engine) -> Generator[Session, None, None]:
    """Sesión directa a la BD de pruebas, para preparar datos o inspeccionarlos."""
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture
def usar_bd_de_pruebas(test_engine: Engine) -> Generator[None, None, None]:
    """Hace que la app use la BD de pruebas (sobrescribe la dependencia `get_db`)."""
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(usar_bd_de_pruebas: None) -> TestClient:
    """Cliente SIN token: solo para probar los 401 y los endpoints públicos."""
    return TestClient(app)


@pytest.fixture
def auth_client(usar_bd_de_pruebas: None) -> TestClient:
    """Cliente con la cabecera `Authorization`: registra un usuario y pide su token."""
    cliente = TestClient(app)
    registro = cliente.post(
        "/auth/register", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    assert registro.status_code == 201, registro.text
    login = cliente.post("/auth/token", data={"username": TEST_USERNAME, "password": TEST_PASSWORD})
    assert login.status_code == 200, login.text
    cliente.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    return cliente
