import sqlite3
import threading
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import get_conn, get_reminders, get_sync_lock
from app.api.errors import ok
from app.api.routes.offers import utc_now
from app.api.schemas import ApplicationOut, ApplicationUpdate, HistoryOut
from app.clients.reminders import RemindersClient
from app.repositories.applications import SqliteApplicationRepository
from app.repositories.offers import SqliteOfferRepository
from app.services.applications import ApplicationService
from app.services.reminder_sync import ReminderSyncService

router = APIRouter(prefix="/api/offers/{offer_id}", tags=["applications"])


def get_service(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    reminders: Annotated[RemindersClient, Depends(get_reminders)],
    lock: Annotated[threading.RLock, Depends(get_sync_lock)],
) -> ApplicationService:
    offers, applications = SqliteOfferRepository(conn), SqliteApplicationRepository(conn)
    sync = ReminderSyncService(conn, offers, applications, reminders, utc_now, lock)
    return ApplicationService(conn, offers, applications, sync, utc_now)


@router.put("/application")
def change_application(
    offer_id: UUID,
    body: ApplicationUpdate,
    service: Annotated[ApplicationService, Depends(get_service)],
) -> dict[str, object]:
    view = service.change(str(offer_id), body.status, body.interview_at)
    return ok(
        ApplicationOut(
            status=view.application.status,
            interview_at=view.application.interview_at,
            reminder_sync=view.application.reminder_sync,
            history=[HistoryOut(status=h.status, changed_at=h.changed_at) for h in view.history],
        )
    )
