"""Reglas de qué recordatorios debe tener una candidatura según su estado (diseño §6)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.core.applications import Status
from app.limits import FOLLOW_UP_DAYS

ReminderType = Literal["follow_up", "interview"]
REMINDER_TYPES: tuple[ReminderType, ...] = ("follow_up", "interview")


@dataclass(frozen=True)
class DesiredReminder:
    type: ReminderType
    due_at: datetime


def desired_reminders(
    status: Status, interview_at: datetime | None, status_changed_at: datetime
) -> list[DesiredReminder]:
    """Enviada: seguimiento a los 7 días. Entrevista: aviso un día antes (o ya, si falta menos).

    Todo se calcula desde el cambio de estado, nunca desde "ahora": volver a sincronizar
    (al renombrar la oferta o tras una caída) da la misma fecha y el recordatorio hecho sigue hecho.
    """
    if status == "sent":
        return [DesiredReminder("follow_up", status_changed_at + timedelta(days=FOLLOW_UP_DAYS))]
    if status == "interview" and interview_at is not None:
        return [
            DesiredReminder("interview", max(interview_at - timedelta(days=1), status_changed_at))
        ]
    return []
