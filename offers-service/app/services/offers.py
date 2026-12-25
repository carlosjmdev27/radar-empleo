"""Casos de uso de las ofertas."""

import contextlib
import sqlite3
import threading
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime

from app.clients.reminders import RemindersClient, RemindersUnavailable
from app.core.applications import Status
from app.core.fit import FitResult, compute_fit
from app.core.types import Requirement
from app.db.connection import snapshot, transaction
from app.repositories.applications import ApplicationRepository
from app.repositories.offers import OfferRepository
from app.repositories.questions import QuestionRepository
from app.repositories.records import (
    ApplicationRecord,
    HistoryRecord,
    OfferRecord,
    QuestionRecord,
    RequirementRecord,
)
from app.repositories.requirements import RequirementRepository
from app.repositories.skills import SkillRepository
from app.services.errors import NotFoundError, ServiceUnavailableError

Clock = Callable[[], datetime]
EDITABLE_FIELDS = frozenset({"title", "company", "url", "description"})


@dataclass(frozen=True)
class OfferSummary:
    offer: OfferRecord
    status: Status
    fit: FitResult


@dataclass(frozen=True)
class OfferDetail:
    offer: OfferRecord
    application: ApplicationRecord
    history: list[HistoryRecord]
    requirements: list[RequirementRecord]
    fit: FitResult
    questions: list[QuestionRecord]


@dataclass(frozen=True)
class OfferEdit:
    offer: OfferRecord
    # Candidatura cuyos recordatorios hay que rehacer (cambió el título o la empresa).
    resync: str | None


def offer_not_found() -> NotFoundError:
    return NotFoundError("OFFER_NOT_FOUND", "La oferta no existe")


class OfferService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        offers: OfferRepository,
        applications: ApplicationRepository,
        requirements: RequirementRepository,
        skills: SkillRepository,
        now: Clock,
        reminders: RemindersClient,
        sync_lock: threading.RLock,
        questions: QuestionRepository,
    ) -> None:
        self.questions = questions
        self.reminders = reminders
        self.sync_lock = sync_lock
        self.conn = conn
        self.offers = offers
        self.applications = applications
        self.requirements = requirements
        self.skills = skills
        self.now = now

    # Va antes que list(): dentro de la clase, "list" taparía al tipo de la anotación.
    def _summaries(self) -> list[OfferSummary]:
        # El encaje se calcula al consultar y no se guarda: así sigue al día si cambia el perfil.
        levels = self.skills.levels_by_name()
        requirements = self.requirements.list_all()
        return [
            OfferSummary(offer, status, _fit(requirements.get(offer.id, []), levels))
            for offer, status in self.offers.list_with_status()
        ]

    def list(self) -> list[OfferSummary]:
        with snapshot(self.conn):
            return self._summaries()

    def get(self, offer_id: str) -> OfferDetail:
        # Todas las lecturas del detalle ven la misma versión de la base.
        with snapshot(self.conn):
            return self._get(offer_id)

    def _get(self, offer_id: str) -> OfferDetail:
        offer = self.get_offer(offer_id)
        application = self.applications.get_by_offer(offer_id)
        if application is None:  # no debería ocurrir: se crean juntas
            raise offer_not_found()
        requirements = self.requirements.list_by_offer(offer_id)
        return OfferDetail(
            offer,
            application,
            self.applications.history(application.id),
            requirements,
            _fit(requirements, self.skills.levels_by_name()),
            self.questions.list_by_offer(offer_id),
        )

    def get_offer(self, offer_id: str) -> OfferRecord:
        offer = self.offers.get(offer_id)
        if offer is None:
            raise offer_not_found()
        return offer

    def create(self, title: str, company: str, url: str | None, description: str) -> OfferRecord:
        timestamp = self.now().isoformat()
        offer = OfferRecord(
            id=str(uuid.uuid4()),
            title=title,
            company=company,
            url=url,
            description=description,
            created_at=timestamp,
            updated_at=timestamp,
        )
        application = ApplicationRecord(
            id=str(uuid.uuid4()),
            offer_id=offer.id,
            status="saved",
            interview_at=None,
            reminder_sync="none",
        )
        # Oferta, candidatura e historial: todo o nada.
        with transaction(self.conn):
            self.offers.insert(offer)
            self.applications.insert(application)
            self.applications.add_history(
                HistoryRecord(str(uuid.uuid4()), application.id, "saved", timestamp)
            )
        return offer

    def update(self, offer_id: str, changes: Mapping[str, str | None]) -> OfferEdit:
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise ValueError(f"Campos no editables: {sorted(unknown)}")
        with transaction(self.conn):
            return self._update(offer_id, changes)

    def _update(self, offer_id: str, changes: Mapping[str, str | None]) -> OfferEdit:
        current = self.get_offer(offer_id)
        offer = replace(
            current,
            title=_text(changes, "title", current.title),
            company=_text(changes, "company", current.company),
            url=changes.get("url", current.url),
            description=_text(changes, "description", current.description),
            updated_at=self.now().isoformat(),
        )
        self.offers.update(offer)
        # El título de los recordatorios incluye título y empresa: si cambian, hay que rehacerlos.
        application = self.applications.get_by_offer(offer_id)
        renamed = (offer.title, offer.company) != (current.title, current.company)
        if renamed and application is not None and application.reminder_sync != "none":
            self.applications.set_sync(application.id, "pending")
            return OfferEdit(offer, resync=application.id)
        return OfferEdit(offer, resync=None)

    def delete(self, offer_id: str) -> None:
        """Primero los recordatorios: si no se pueden borrar, no se borra nada (sin huérfanos)."""
        # Con el cerrojo: ninguna sincronización puede volver a poner recordatorios entre
        # el borrado en reminders-service y el borrado de la oferta.
        with self.sync_lock:
            self._delete(offer_id)

    def _delete(self, offer_id: str) -> None:
        application = self.applications.get_by_offer(offer_id)
        if self.offers.get(offer_id) is None or application is None:
            raise offer_not_found()
        # 'none': nunca cambió de estado, así que no tiene recordatorios que borrar.
        if application.reminder_sync != "none":
            self._delete_reminders(application.id)
        try:
            deleted = self.offers.delete(offer_id)
        except sqlite3.Error:
            # Los recordatorios ya se borraron: se marca pendiente para que el reintento los
            # vuelva a poner. Si la base sigue fallando, se queda como estaba.
            with contextlib.suppress(sqlite3.Error):
                self.applications.set_sync(application.id, "pending")
            raise
        if not deleted:
            raise offer_not_found()

    def _delete_reminders(self, application_id: str) -> None:
        try:
            self.reminders.delete_reminders(application_id)
        except RemindersUnavailable:
            raise ServiceUnavailableError(
                "REMINDERS_UNAVAILABLE",
                "El servicio de recordatorios no responde; inténtalo en un momento",
            ) from None


def _text(changes: Mapping[str, str | None], field: str, current: str) -> str:
    value = changes.get(field, current)
    if value is None:
        raise ValueError(f"El campo {field} no admite null")
    return value


def _fit(requirements: list[RequirementRecord], levels: Mapping[str, int]) -> FitResult:
    return compute_fit([Requirement(r.name, r.kind) for r in requirements], levels)
