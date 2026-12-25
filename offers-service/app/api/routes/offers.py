import sqlite3
import threading
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_conn, get_reminders, get_sync_lock, utc_now
from app.api.errors import ok
from app.api.routes.reminder_sync import build_sync_service
from app.api.schemas import (
    ApplicationOut,
    FitOut,
    HistoryOut,
    OfferCreate,
    OfferDetailOut,
    OfferOut,
    OfferSummaryOut,
    OfferUpdate,
    QuestionOut,
    RequirementOut,
)
from app.clients.reminders import RemindersClient
from app.repositories.applications import SqliteApplicationRepository
from app.repositories.offers import SqliteOfferRepository
from app.repositories.questions import SqliteQuestionRepository
from app.repositories.requirements import SqliteRequirementRepository
from app.repositories.skills import SqliteSkillRepository
from app.services.offers import OfferDetail, OfferService

router = APIRouter(prefix="/api/offers", tags=["offers"])


def get_service(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    reminders: Annotated[RemindersClient, Depends(get_reminders)],
    sync_lock: Annotated[threading.RLock, Depends(get_sync_lock)],
) -> OfferService:
    return OfferService(
        conn,
        SqliteOfferRepository(conn),
        SqliteApplicationRepository(conn),
        SqliteRequirementRepository(conn),
        SqliteSkillRepository(conn),
        utc_now,
        reminders,
        sync_lock,
        SqliteQuestionRepository(conn),
    )


Service = Annotated[OfferService, Depends(get_service)]


def detail_out(detail: OfferDetail) -> OfferDetailOut:
    application = ApplicationOut(
        status=detail.application.status,
        interview_at=detail.application.interview_at,
        reminder_sync=detail.application.reminder_sync,
        history=[HistoryOut(status=h.status, changed_at=h.changed_at) for h in detail.history],
    )
    requirements = [RequirementOut.from_record(r) for r in detail.requirements]
    return OfferDetailOut(
        **asdict(detail.offer),
        application=application,
        requirements=requirements,
        fit=FitOut(**asdict(detail.fit)),
        questions=[QuestionOut.from_record(q) for q in detail.questions],
    )


@router.get("")
def list_offers(service: Service) -> dict[str, object]:
    return ok(
        [
            OfferSummaryOut(
                id=s.offer.id,
                title=s.offer.title,
                company=s.offer.company,
                status=s.status,
                created_at=s.offer.created_at,
                fit_score=s.fit.score,
            )
            for s in service.list()
        ]
    )


@router.post("", status_code=201)
def create_offer(body: OfferCreate, service: Service) -> dict[str, object]:
    url = str(body.url) if body.url else None
    offer = service.create(body.title, body.company, url, body.description)
    return ok(OfferOut(**asdict(offer)))


@router.get("/{offer_id}")
def get_offer(offer_id: UUID, service: Service) -> dict[str, object]:
    return ok(detail_out(service.get(str(offer_id))))


@router.patch("/{offer_id}")
def update_offer(
    offer_id: UUID,
    body: OfferUpdate,
    service: Service,
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    reminders: Annotated[RemindersClient, Depends(get_reminders)],
    sync_lock: Annotated[threading.RLock, Depends(get_sync_lock)],
) -> dict[str, object]:
    changes = body.model_dump(exclude_unset=True)
    if changes.get("url") is not None:
        changes["url"] = str(body.url)
    edit = service.update(str(offer_id), changes)
    if edit.resync is not None:
        # Después del COMMIT, como al cambiar de estado: si reminders-service no responde,
        # la edición queda guardada y la candidatura, pendiente de sincronizar.
        build_sync_service(conn, reminders, sync_lock).sync(edit.resync)
    return ok(OfferOut(**asdict(edit.offer)))


@router.delete("/{offer_id}", status_code=204)
def delete_offer(offer_id: UUID, service: Service) -> Response:
    service.delete(str(offer_id))
    return Response(status_code=204)
