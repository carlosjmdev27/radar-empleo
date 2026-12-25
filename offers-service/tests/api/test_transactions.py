"""Lecturas y escrituras que deben ir dentro de una transacción (menores aplazados del sprint 1)."""

import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.routes import applications as application_routes
from app.db.connection import transaction
from app.db.migrations import migrate
from app.repositories.applications import SqliteApplicationRepository
from app.repositories.offers import SqliteOfferRepository
from app.repositories.skills import SqliteSkillRepository


def spy_in_transaction(monkeypatch: pytest.MonkeyPatch, cls: type[Any], method: str) -> list[bool]:
    """Sustituye un método del repositorio por uno que anota si corre dentro de una transacción."""
    seen: list[bool] = []
    original: Callable[..., Any] = getattr(cls, method)

    def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
        seen.append(self.conn.in_transaction)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(cls, method, wrapper)
    return seen


def test_offer_patch_reads_and_writes_in_one_transaction(
    client: TestClient, offer_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads = spy_in_transaction(monkeypatch, SqliteOfferRepository, "get")
    writes = spy_in_transaction(monkeypatch, SqliteOfferRepository, "update")
    assert client.patch(f"/api/offers/{offer_id}", json={"title": "Nuevo"}).status_code == 200
    assert reads == [True]
    assert writes == [True]


def test_skill_patch_reads_and_writes_in_one_transaction(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    skill = client.post("/api/skills", json={"name": "Python", "level": 1}).json()["data"]
    reads = spy_in_transaction(monkeypatch, SqliteSkillRepository, "get")
    writes = spy_in_transaction(monkeypatch, SqliteSkillRepository, "update")
    assert client.patch(f"/api/skills/{skill['id']}", json={"level": 3}).status_code == 200
    assert reads == [True]
    assert writes == [True]


def test_offer_detail_and_list_read_from_one_snapshot(
    client: TestClient, offer_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    history = spy_in_transaction(monkeypatch, SqliteApplicationRepository, "history")
    statuses = spy_in_transaction(monkeypatch, SqliteOfferRepository, "list_with_status")
    assert client.get(f"/api/offers/{offer_id}").status_code == 200
    assert client.get("/api/offers").status_code == 200
    assert history == [True]
    assert statuses == [True]


def test_status_change_takes_the_time_inside_the_transaction(
    client: TestClient, offer_id: str, monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    probe = sqlite3.connect(settings.db_path, check_same_thread=False)
    seen: list[bool] = []

    def clock() -> datetime:
        # Si otra conexión no puede escribir, la transacción de escritura ya está abierta.
        try:
            probe.execute("BEGIN IMMEDIATE")
            probe.execute("ROLLBACK")
            seen.append(False)
        except sqlite3.OperationalError:
            seen.append(True)
        return datetime.now(UTC)

    probe.execute("PRAGMA busy_timeout = 0")
    monkeypatch.setattr(application_routes, "utc_now", clock)
    r = client.put(f"/api/offers/{offer_id}/application", json={"status": "sent"})
    probe.close()
    assert r.status_code == 200
    assert seen[0] is True


def test_failed_commit_is_rolled_back(migrated_conn: sqlite3.Connection) -> None:
    # Con las claves foráneas diferidas, la violación salta en el COMMIT, no en el INSERT.
    with pytest.raises(sqlite3.IntegrityError), transaction(migrated_conn):
        migrated_conn.execute("PRAGMA defer_foreign_keys = ON")
        migrated_conn.execute(
            "INSERT INTO applications (id, offer_id, status) VALUES ('a', 'no-existe', 'saved')"
        )
    assert not migrated_conn.in_transaction
    assert migrated_conn.execute("SELECT count(*) FROM applications").fetchone()[0] == 0


def test_migrate_reads_version_inside_the_transaction(
    migrated_conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    migrated_conn.execute("PRAGMA user_version = 0")
    seen: list[bool] = []

    class Spy:
        """Envuelve la conexión para ver si la versión se lee con la transacción ya abierta."""

        def __init__(self, conn: sqlite3.Connection) -> None:
            self.conn = conn

        def execute(self, sql: str, *args: Any) -> sqlite3.Cursor:
            if sql.startswith("PRAGMA user_version") and "=" not in sql:
                seen.append(self.conn.in_transaction)
            if sql.startswith("CREATE"):
                return self.conn.execute("SELECT 1")  # el esquema ya existe
            return self.conn.execute(sql, *args)

    migrate(Spy(migrated_conn))  # type: ignore[arg-type]
    assert seen
    assert all(seen)
    assert migrated_conn.execute("PRAGMA user_version").fetchone()[0] == 1


def test_failed_delete_after_removing_reminders_leaves_sync_pending(
    client: TestClient, offer_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.put(f"/api/offers/{offer_id}/application", json={"status": "sent"})

    def fail(*_: object) -> bool:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(SqliteOfferRepository, "delete", fail)
    assert client.delete(f"/api/offers/{offer_id}").status_code == 500
    monkeypatch.undo()
    # Los recordatorios ya se borraron: queda pendiente para que el reintento los vuelva a poner.
    detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "pending"
