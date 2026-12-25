"""Casos de uso de la candidatura: cambios de estado con su historial."""

import sqlite3
import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from app.core.applications import STATUS_LABEL, Status, is_transition_allowed
from app.db.connection import transaction
from app.repositories.applications import ApplicationRepository
from app.repositories.offers import OfferRepository
from app.repositories.records import ApplicationRecord, HistoryRecord
from app.services.errors import BusinessRuleError
from app.services.offers import Clock, offer_not_found
from app.services.reminder_sync import ReminderSyncService


@dataclass(frozen=True)
class ApplicationView:
    application: ApplicationRecord
    history: list[HistoryRecord]


class ApplicationService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        offers: OfferRepository,
        applications: ApplicationRepository,
        sync: ReminderSyncService,
        now: Clock,
    ) -> None:
        self.conn = conn
        self.offers = offers
        self.applications = applications
        self.sync = sync
        self.now = now

    def change(
        self, offer_id: str, status: Status, interview_at: datetime | None
    ) -> ApplicationView:
        # Leer, validar y escribir dentro de la misma transacción: nadie cambia el estado
        # entre la comprobación de la transición y la escritura. La hora se toma ya dentro,
        # para que el orden del historial siga el orden real de los cambios.
        with transaction(self.conn):
            now = self.now()
            current = self.applications.get_by_offer(offer_id)
            if self.offers.get(offer_id) is None or current is None:
                raise offer_not_found()
            _check_change(current.status, status, interview_at, now)
            updated = replace(
                current,
                status=status,
                interview_at=_to_utc(interview_at) if interview_at else current.interview_at,
                # Se marca pendiente en la misma transacción: si el proceso muere antes de
                # sincronizar, el reintento la encontrará.
                reminder_sync="pending",
            )
            self.applications.update(updated)
            self.applications.add_history(
                HistoryRecord(str(uuid.uuid4()), current.id, status, now.isoformat())
            )
            history = self.applications.history(current.id)
        # Después del COMMIT: el estado ya está guardado aunque reminders-service esté caído.
        synced = self.sync.sync(updated.id)
        return ApplicationView(
            replace(updated, reminder_sync="synced" if synced else "pending"), history
        )


def _check_change(
    current: Status, new: Status, interview_at: datetime | None, now: datetime
) -> None:
    if not is_transition_allowed(current, new):
        raise BusinessRuleError(
            "INVALID_TRANSITION",
            f"No se puede pasar de «{STATUS_LABEL[current]}» a «{STATUS_LABEL[new]}»",
        )
    if new != "interview":
        return
    if interview_at is None:
        raise BusinessRuleError("INTERVIEW_DATE_REQUIRED", "Indica la fecha de la entrevista")
    if interview_at <= now:
        raise BusinessRuleError(
            "INTERVIEW_DATE_IN_PAST", "La fecha de la entrevista debe ser futura"
        )


def _to_utc(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat()
