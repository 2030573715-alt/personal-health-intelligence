from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import build_engine, build_session_factory, get_db
from app.main import app
from app.api.v1.imports import get_import_session_factory
from tests.helpers import upgrade_database


@pytest.fixture()
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def empty_database_url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'phi_test.db'}"


@pytest.fixture()
def database_url(empty_database_url: str) -> str:
    upgrade_database(empty_database_url)
    return empty_database_url


@pytest.fixture()
def db_engine(database_url: str) -> Iterator[Engine]:
    engine = build_engine(database_url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def session_factory(db_engine: Engine) -> sessionmaker[Session]:
    return build_session_factory(db_engine)


@pytest.fixture()
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as db_session:
        yield db_session


@pytest.fixture()
def api_client(session_factory: sessionmaker[Session]) -> Iterator[TestClient]:
    """TestClient with import/read dependencies pointed at the temp database."""

    def override_get_db() -> Iterator[Session]:
        with session_factory() as db_session:
            yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_import_session_factory] = lambda: session_factory
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
