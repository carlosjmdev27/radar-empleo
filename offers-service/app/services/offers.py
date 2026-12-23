"""Casos de uso de las ofertas."""

import sqlite3
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime

from app.core.applications import Status
from app.core.fit import FitResult, compute_fit
from app.core.types import Requirement
from app.db.connection import transaction
from app.repositories.applications import ApplicationRepository
from app.repositories.offers import OfferRepository
from app.repositories.records import (
    ApplicationRecord,
    HistoryRecord,
    OfferRecord,
    RequirementRecord,
)
from app.repositories.requirements import RequirementRepository
from app.repositories.skills import SkillRepository
from app.services.errors import NotFoundError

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
    ) -> None:
        self.conn = conn
        self.offers = offers
        self.applications = applications
        self.requirements = requirements
        self.skills = skills
        self.now = now

    def list(self) -> list[OfferSummary]:
        # El encaje se calcula al consultar y no se guarda: así sigue al día si cambia el perfil.
        levels = self.skills.levels_by_name()
        requirements = self.requirements.list_all()
        return [
            OfferSummary(offer, status, _fit(requirements.get(offer.id, []), levels))
            for offer, status in self.offers.list_with_status()
        ]

    def get(self, offer_id: str) -> OfferDetail:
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

    def update(self, offer_id: str, changes: Mapping[str, str | None]) -> OfferRecord:
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise ValueError(f"Campos no editables: {sorted(unknown)}")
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
        return offer

    def delete(self, offer_id: str) -> None:
        if not self.offers.delete(offer_id):
            raise offer_not_found()


def _text(changes: Mapping[str, str | None], field: str, current: str) -> str:
    value = changes.get(field, current)
    if value is None:
        raise ValueError(f"El campo {field} no admite null")
    return value


def _fit(requirements: list[RequirementRecord], levels: Mapping[str, int]) -> FitResult:
    return compute_fit([Requirement(r.name, r.kind) for r in requirements], levels)
