"""Fixtures compartidas: BD PostgreSQL de pruebas, sesión y cliente HTTP."""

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
def client(test_engine: Engine) -> Generator[TestClient, None, None]:
    """Cliente HTTP con `get_db` apuntando a la BD de pruebas."""
    factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def override_get_db() -> Generator[Session, None, None]:
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
