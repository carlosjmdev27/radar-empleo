"""Conexión SQLite y transacciones explícitas."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    # isolation_level=None: sin transacciones implícitas; las abrimos con transaction().
    # check_same_thread=False: FastAPI puede usar la conexión desde otro hilo de su pool.
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """Todo o nada: COMMIT si el bloque termina bien, ROLLBACK si lanza una excepción."""
    # IMMEDIATE toma el bloqueo de escritura al empezar: si otra conexión está escribiendo,
    # se espera (busy_timeout) en vez de fallar a mitad con "database is locked".
    with _open(conn, "BEGIN IMMEDIATE"):
        yield


@contextmanager
def snapshot(conn: sqlite3.Connection) -> Iterator[None]:
    """Varias lecturas que ven la base en el mismo instante (sin bloquear a los que escriben)."""
    with _open(conn, "BEGIN DEFERRED"):
        yield


@contextmanager
def _open(conn: sqlite3.Connection, begin: str) -> Iterator[None]:
    conn.execute(begin)
    try:
        yield
        # Un COMMIT también puede fallar (p. ej. una clave foránea diferida): se deshace igual.
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
