"""Sincroniza los recordatorios de una candidatura con reminders-service, tolerando caídas.

Se llama siempre FUERA de una transacción: la llamada HTTP puede tardar hasta 3 s y no debe
retener el bloqueo de escritura de SQLite. Si reminders-service falla, la candidatura queda
'pending' y se reintenta después (al arrancar o con POST /api/reminder-sync).
"""

import logging
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.clients.reminders import RemindersClient, RemindersUnavailable
from app.core.reminders import REMINDER_TYPES, DesiredReminder, ReminderType, desired_reminders
from app.db.connection import transaction
from app.limits import REMINDER_TITLE_MAX
from app.repositories.applications import ApplicationRepository
from app.repositories.offers import OfferRepository
from app.services.offers import Clock

logger = logging.getLogger(__name__)

_TITLE_PREFIX: dict[ReminderType, str] = {
    "follow_up": "Hacer seguimiento",
    "interview": "Entrevista mañana",
}


# synced: al día; unavailable: el servicio no respondió; changed: la candidatura o la oferta
# cambiaron mientras se sincronizaba (queda pendiente y la sincronización de ese cambio lo arregla).
Outcome = Literal["synced", "unavailable", "changed"]


@dataclass(frozen=True)
class SyncSummary:
    synced: int
    failed: int


# Si falta menos de un día, el aviso vence ya y "mañana" sería falso.
_SOON_PREFIX = "Entrevista en menos de 24 h"


def reminder_title(
    type: ReminderType, offer_title: str, company: str | None, *, soon: bool = False
) -> str:
    prefix = _SOON_PREFIX if type == "interview" and soon else _TITLE_PREFIX[type]
    base = f"{prefix}: {offer_title}"
    return _cut(f"{base} · {company}" if company else base, REMINDER_TITLE_MAX)


def _cut(text: str, max_units: int) -> str:
    """Recorta a max_units unidades UTF-16, sin partir un emoji en dos.

    Zod v4 cuenta puntos de código; contar unidades UTF-16 es más estricto, así que siempre cabe.
    """
    encoded = text.encode("utf-16-le")
    if len(encoded) <= max_units * 2:
        return text
    return encoded[: (max_units - 1) * 2].decode("utf-16-le", errors="ignore") + "…"


class ReminderSyncService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        offers: OfferRepository,
        applications: ApplicationRepository,
        reminders: RemindersClient,
        now: Clock,
        lock: threading.RLock,
    ) -> None:
        self.lock = lock
        self.conn = conn
        self.offers = offers
        self.applications = applications
        self.reminders = reminders
        self.now = now

    def sync(self, application_id: str) -> bool:
        """Deja en reminders-service justo los recordatorios que tocan. True si quedó al día.

        El cerrojo (uno por proceso) impide que dos sincronizaciones, o una sincronización y el
        borrado de la oferta, mezclen sus llamadas a reminders-service.
        """
        return self._attempt(application_id) == "synced"

    def _attempt(self, application_id: str) -> Outcome:
        with self.lock:
            try:
                return self._sync(application_id)
            except Exception:
                # El estado ya está guardado: cualquier fallo aquí deja la candidatura pendiente
                # (se reintentará) en vez de devolver un 500 que invite a repetir el cambio.
                logger.exception("Sincronización fallida de %s; queda pendiente", application_id)
                return "unavailable"

    def _sync(self, application_id: str) -> Outcome:
        # Estado, oferta y hora del último cambio se leen juntos, en una sola transacción corta.
        with transaction(self.conn):
            application = self.applications.get(application_id)
            offer = self.offers.get(application.offer_id) if application else None
            changed_at = self.applications.last_change(application_id)
        if application is None or offer is None:
            return "synced"
        desired = desired_reminders(
            application.status,
            datetime.fromisoformat(application.interview_at) if application.interview_at else None,
            datetime.fromisoformat(changed_at) if changed_at else self.now(),
        )
        try:
            # Se quitan los tipos que ya no tocan y se ponen (crear o actualizar) los que sí.
            # Sin "borrar todo": un recordatorio marcado como hecho sigue hecho si su fecha no
            # cambia (p. ej. al renombrar la oferta). Las dos llamadas son idempotentes.
            wanted = {reminder.type for reminder in desired}
            for kind in REMINDER_TYPES:
                if kind not in wanted:
                    self.reminders.delete_reminder(application_id, kind)
            now = self.now()
            for reminder in desired:
                self._put(application_id, reminder, offer.title, offer.company, now)
        except RemindersUnavailable as exc:
            # El mensaje de la excepción nunca lleva la clave: es seguro registrarlo.
            logger.warning("Recordatorios pendientes de %s: %s", application_id, exc)
            return "unavailable"
        with transaction(self.conn):
            # Solo se marca al día si nadie cambió el estado, ni el título o la empresa (que van
            # en el texto del recordatorio), mientras hablábamos con el servicio.
            now_offer = self.offers.get(application.offer_id)
            unchanged = self.applications.last_change(application_id) == changed_at and (
                now_offer is not None
                and (now_offer.title, now_offer.company) == (offer.title, offer.company)
            )
            if unchanged:
                self.applications.set_sync(application_id, "synced")
        return "synced" if unchanged else "changed"

    def retry_pending(self) -> SyncSummary:
        """Reintenta las pendientes. Para en el primer fallo: si el servicio está caído,
        no tiene sentido esperar 3 s por cada una. `failed` = las que siguen pendientes."""
        pending = self.applications.list_pending_sync()
        synced = 0
        for position, application_id in enumerate(pending):
            outcome = self._attempt(application_id)
            if outcome == "unavailable":
                return SyncSummary(synced=synced, failed=len(pending) - position)
            synced += outcome == "synced"
        return SyncSummary(synced=synced, failed=len(pending) - synced)

    def _put(
        self,
        application_id: str,
        reminder: DesiredReminder,
        title: str,
        company: str | None,
        now: datetime,
    ) -> None:
        soon = reminder.due_at <= now
        self.reminders.put_reminder(
            application_id,
            reminder.type,
            reminder_title(reminder.type, title, company, soon=soon),
            reminder.due_at,
        )
