import sqlite3
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import get_conn
from app.api.errors import ok
from app.api.routes.offers import utc_now
from app.api.schemas import ApplicationOut, ApplicationUpdate, HistoryOut
from app.repositories.applications import SqliteApplicationRepository
from app.repositories.offers import SqliteOfferRepository
from app.services.applications import ApplicationService

router = APIRouter(prefix="/api/offers/{offer_id}", tags=["applications"])


def get_service(conn: Annotated[sqlite3.Connection, Depends(get_conn)]) -> ApplicationService:
    return ApplicationService(
        conn, SqliteOfferRepository(conn), SqliteApplicationRepository(conn), utc_now
    )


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
            history=[HistoryOut(status=h.status, changed_at=h.changed_at) for h in view.history],
        )
    )
