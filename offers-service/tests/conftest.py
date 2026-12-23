import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.connection import connect
from app.db.migrations import migrate
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(db_path=tmp_path / "test.sqlite")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def migrated_conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(tmp_path / "migrated.sqlite")
    migrate(conn)
    yield conn
    conn.close()


@pytest.fixture
def offer_id(client: TestClient) -> str:
    r = client.post(
        "/api/offers", json={"title": "Junior", "description": "Python y SQL. Se valora React."}
    )
    offer: str = r.json()["data"]["id"]
    return offer
