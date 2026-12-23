"""Filas de la base de datos tal como las devuelven los repositorios."""

from dataclasses import dataclass
from typing import Literal

from app.core.applications import Status
from app.core.types import RequirementKind

RequirementSource = Literal["rules", "ai", "manual"]
ReminderSync = Literal["none", "pending", "synced"]


@dataclass(frozen=True)
class SkillRecord:
    id: str
    name: str
    level: int


@dataclass(frozen=True)
class OfferRecord:
    id: str
    title: str
    company: str
    url: str | None
    description: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class ApplicationRecord:
    id: str
    offer_id: str
    status: Status
    interview_at: str | None
    reminder_sync: ReminderSync


@dataclass(frozen=True)
class HistoryRecord:
    id: str
    application_id: str
    status: Status
    changed_at: str


@dataclass(frozen=True)
class RequirementRecord:
    id: str
    offer_id: str
    name: str
    kind: RequirementKind
    source: RequirementSource


@dataclass(frozen=True)
class QuestionRecord:
    id: str
    offer_id: str
    question: str
    hint: str | None
