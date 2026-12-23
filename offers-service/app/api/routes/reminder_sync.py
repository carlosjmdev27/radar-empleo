import sqlite3
import threading
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_conn, get_reminders, get_sync_lock
from app.api.errors import ok
from app.api.routes.offers import utc_now
from app.clients.reminders import RemindersClient
from app.repositories.applications import SqliteApplicationRepository
from app.repositories.offers import SqliteOfferRepository
from app.services.reminder_sync import ReminderSyncService

router = APIRouter(prefix="/api/reminder-sync", tags=["reminders"])


def build_sync_service(
    conn: sqlite3.Connection, reminders: RemindersClient, lock: threading.RLock
) -> ReminderSyncService:
    return ReminderSyncService(
        conn,
        SqliteOfferRepository(conn),
        SqliteApplicationRepository(conn),
        reminders,
        utc_now,
        lock,
    )


@router.post("")
def retry_pending(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    reminders: Annotated[RemindersClient, Depends(get_reminders)],
    lock: Annotated[threading.RLock, Depends(get_sync_lock)],
) -> dict[str, object]:
    """Reintenta las candidaturas con recordatorios pendientes de sincronizar."""
    summary = build_sync_service(conn, reminders, lock).retry_pending()
    return ok({"synced": summary.synced, "failed": summary.failed})
