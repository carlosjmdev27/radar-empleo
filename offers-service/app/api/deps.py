"""Dependencias de FastAPI compartidas por las rutas."""

import sqlite3
import threading
from collections.abc import Iterator
from datetime import UTC, datetime

from fastapi import Request

from app.clients.ai import AiClient
from app.clients.reminders import RemindersClient
from app.db.connection import connect


def utc_now() -> datetime:
    """Reloj de los servicios; los tests lo sustituyen."""
    return datetime.now(UTC)


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    """Una conexión por petición, que se cierra al terminar."""
    conn = connect(request.app.state.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


def get_reminders(request: Request) -> RemindersClient:
    client: RemindersClient = request.app.state.reminders
    return client


def get_sync_lock(request: Request) -> threading.RLock:
    lock: threading.RLock = request.app.state.sync_lock
    return lock


def get_ai(request: Request) -> AiClient | None:
    ai: AiClient | None = request.app.state.ai
    return ai
