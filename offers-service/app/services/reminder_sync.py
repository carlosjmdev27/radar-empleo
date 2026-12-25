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

from app.clients.reminders import RemindersClient, RemindersUnavailable
from app.core.reminders import DesiredReminder, ReminderType, desired_reminders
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
        """Borra los recordatorios de la candidatura y pone los que tocan. True si quedó al día.

        El cerrojo (uno por proceso) impide que dos sincronizaciones, o una sincronización y el
        borrado de la oferta, mezclen sus llamadas a reminders-service.
        """
        with self.lock:
            try:
                return self._sync(application_id)
            except Exception:
                # El estado ya está guardado: cualquier fallo aquí deja la candidatura pendiente
                # (se reintentará) en vez de devolver un 500 que invite a repetir el cambio.
                logger.exception("Sincronización fallida de %s; queda pendiente", application_id)
                return False

    def _sync(self, application_id: str) -> bool:
        # Estado, oferta y hora del último cambio se leen juntos, en una sola transacción corta.
        with transaction(self.conn):
            application = self.applications.get(application_id)
            offer = self.offers.get(application.offer_id) if application else None
            changed_at = self.applications.last_change(application_id)
        if application is None or offer is None:
            return True
        desired = desired_reminders(
            application.status,
            datetime.fromisoformat(application.interview_at) if application.interview_at else None,
            datetime.fromisoformat(changed_at) if changed_at else self.now(),
            self.now(),
        )
        try:
            # Borrar y volver a poner: así un reintento nunca duplica ni deja uno viejo.
            self.reminders.delete_reminders(application_id)
            now = self.now()
            for reminder in desired:
                self._put(application_id, reminder, offer.title, offer.company, now)
        except RemindersUnavailable as exc:
            # El mensaje de la excepción nunca lleva la clave: es seguro registrarlo.
            logger.warning("Recordatorios pendientes de %s: %s", application_id, exc)
            return False
        with transaction(self.conn):
            # Solo se marca al día si nadie cambió el estado mientras hablábamos con el servicio;
            # si cambió, queda pendiente y la sincronización de ese otro cambio lo arregla.
            unchanged = self.applications.last_change(application_id) == changed_at
            if unchanged:
                self.applications.set_sync(application_id, "synced")
        return unchanged

    def retry_pending(self) -> SyncSummary:
        """Reintenta las pendientes. Para en el primer fallo: si el servicio está caído,
        no tiene sentido esperar 3 s por cada una. `failed` = las que siguen pendientes."""
        pending = self.applications.list_pending_sync()
        synced = 0
        for application_id in pending:
            if not self.sync(application_id):
                return SyncSummary(synced=synced, failed=len(pending) - synced)
            synced += 1
        return SyncSummary(synced=synced, failed=0)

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
