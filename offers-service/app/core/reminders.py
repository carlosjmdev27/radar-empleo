"""Reglas de qué recordatorios debe tener una candidatura según su estado (diseño §6)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.core.applications import Status
from app.limits import FOLLOW_UP_DAYS

ReminderType = Literal["follow_up", "interview"]


@dataclass(frozen=True)
class DesiredReminder:
    type: ReminderType
    due_at: datetime


def desired_reminders(
    status: Status, interview_at: datetime | None, status_changed_at: datetime, now: datetime
) -> list[DesiredReminder]:
    """Enviada: seguimiento a los 7 días. Entrevista: aviso un día antes (o ya, si falta menos)."""
    if status == "sent":
        return [DesiredReminder("follow_up", status_changed_at + timedelta(days=FOLLOW_UP_DAYS))]
    if status == "interview" and interview_at is not None:
        return [DesiredReminder("interview", max(interview_at - timedelta(days=1), now))]
    return []
