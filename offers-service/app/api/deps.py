"""Dependencias de FastAPI compartidas por las rutas."""

import sqlite3
from collections.abc import Iterator

from fastapi import Request

from app.db.connection import connect


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    """Una conexión por petición, que se cierra al terminar."""
    conn = connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()
