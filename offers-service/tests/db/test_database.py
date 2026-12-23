import sqlite3
from pathlib import Path

import pytest

from app.db.connection import connect, transaction
from app.db.migrations import MIGRATIONS, migrate
from app.main import create_app
from tests.conftest import make_settings


def test_pragmas_applied(tmp_path: Path) -> None:
    conn = connect(tmp_path / "a.sqlite")
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    conn.close()


def test_connect_creates_parent_folder(tmp_path: Path) -> None:
    connect(tmp_path / "sub" / "a.sqlite").close()
    assert (tmp_path / "sub" / "a.sqlite").exists()


def test_migrate_sets_version_and_is_idempotent(tmp_path: Path) -> None:
    conn = connect(tmp_path / "a.sqlite")
    migrate(conn)
    migrate(conn)
    assert conn.execute("PRAGMA user_version").fetchone()[0] == len(MIGRATIONS)
    conn.close()


def test_transaction_commits(migrated_conn: sqlite3.Connection) -> None:
    with transaction(migrated_conn):
        migrated_conn.execute("INSERT INTO skills VALUES ('1', 'python', 2)")
    assert migrated_conn.execute("SELECT count(*) FROM skills").fetchone()[0] == 1


def test_transaction_rolls_back_on_error(migrated_conn: sqlite3.Connection) -> None:
    with pytest.raises(RuntimeError), transaction(migrated_conn):
        migrated_conn.execute("INSERT INTO skills VALUES ('1', 'python', 2)")
        raise RuntimeError
    assert migrated_conn.execute("SELECT count(*) FROM skills").fetchone()[0] == 0


def test_level_check_constraint(migrated_conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        migrated_conn.execute("INSERT INTO skills VALUES ('1', 'python', 4)")


def test_one_application_per_offer(migrated_conn: sqlite3.Connection) -> None:
    migrated_conn.execute("INSERT INTO offers VALUES ('o1', 't', '', NULL, '', 'x', 'x')")
    migrated_conn.execute(
        "INSERT INTO applications (id, offer_id, status) VALUES ('a1', 'o1', 'saved')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        migrated_conn.execute(
            "INSERT INTO applications (id, offer_id, status) VALUES ('a2', 'o1', 'saved')"
        )


def test_foreign_key_enforced(migrated_conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        migrated_conn.execute(
            "INSERT INTO requirements VALUES ('r1', 'missing', 'python', 'required', 'rules')"
        )


def test_create_app_creates_database(tmp_path: Path) -> None:
    create_app(make_settings(tmp_path / "sub" / "x.sqlite"))
    assert (tmp_path / "sub" / "x.sqlite").exists()


def test_transaction_takes_write_lock_immediately(tmp_path: Path) -> None:
    path = tmp_path / "lock.sqlite"
    conn = connect(path)
    migrate(conn)
    other = connect(path)
    other.execute("PRAGMA busy_timeout = 0")
    with transaction(conn), pytest.raises(sqlite3.OperationalError):
        other.execute("INSERT INTO skills VALUES ('1', 'python', 2)")
    conn.close()
    other.close()
