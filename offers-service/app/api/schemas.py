"""Esquemas de entrada y salida de la API (validación en frontera con Pydantic)."""

import re
from datetime import UTC
from typing import Annotated, ClassVar, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    UrlConstraints,
    model_validator,
)

from app.core.applications import Status
from app.core.normalize import normalize_skill
from app.core.types import RequirementKind
from app.limits import COMPANY_MAX, DESCRIPTION_MAX, SKILL_NAME_MAX, TITLE_MAX, URL_MAX
from app.repositories.records import (
    QuestionRecord,
    ReminderSync,
    RequirementRecord,
    RequirementSource,
)


def _valid_once_normalized(name: str) -> str:
    """La normalización puede vaciar o alargar el nombre: se valida también el resultado."""
    normalized = normalize_skill(name)
    if not normalized:
        raise ValueError("El nombre no puede quedar vacío")
    if len(normalized) > SKILL_NAME_MAX:
        raise ValueError(f"El nombre no puede superar {SKILL_NAME_MAX} caracteres")
    return name


SkillName = Annotated[
    str, Field(min_length=1, max_length=SKILL_NAME_MAX), AfterValidator(_valid_once_normalized)
]


def _integer_only(value: object) -> object:
    """Rechaza true o 2.0, que Pydantic convertiría en 1 y 2."""
    if type(value) is not int:
        raise ValueError("El nivel debe ser un número entero: 1, 2 o 3")
    return value


Level = Annotated[Literal[1, 2, 3], BeforeValidator(_integer_only)]


class StrictModel(BaseModel):
    """Rechaza campos desconocidos y recorta los espacios de los textos."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="before")
    @classmethod
    def _no_nul_characters(cls, data: object) -> object:
        # SQLite corta los textos en el carácter NUL: "\x00abc" contaría como vacío.
        if isinstance(data, dict) and any(
            isinstance(v, str) and "\x00" in v for v in data.values()
        ):
            raise ValueError("Los textos no pueden contener el carácter NUL")
        return data


class AtLeastOneField(StrictModel):
    """Para PATCH: al menos un campo, y null solo en los campos que lo admiten."""

    NULLABLE: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _not_empty(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo")
        nulls = {f for f in self.model_fields_set - self.NULLABLE if getattr(self, f) is None}
        if nulls:
            raise ValueError(f"Estos campos no admiten null: {', '.join(sorted(nulls))}")
        return self


class SkillCreate(StrictModel):
    name: SkillName
    level: Level


class SkillUpdate(AtLeastOneField):
    name: SkillName | None = None
    level: Level | None = None


class SkillOut(BaseModel):
    id: str
    name: str
    level: int


Title = Annotated[str, Field(min_length=1, max_length=TITLE_MAX)]
Company = Annotated[str, Field(max_length=COMPANY_MAX)]
Description = Annotated[str, Field(max_length=DESCRIPTION_MAX)]


def _stored_length_within_limit(url: HttpUrl) -> HttpUrl:
    """HttpUrl normaliza (codifica acentos y espacios, añade "/"): se mide lo que se guarda."""
    if len(str(url)) > URL_MAX:
        raise ValueError(f"La URL no puede superar {URL_MAX} caracteres")
    return url


def _starts_like_http_url(value: object) -> object:
    # HttpUrl "repara" textos como "http:/a.com" o "a.com"; aquí se exige la forma completa.
    if not isinstance(value, str):
        return value
    value = value.strip()
    if not re.match(r"(?i)https?://[^/\s]", value):
        raise ValueError("La URL debe empezar por http:// o https:// seguido del dominio")
    return value


def _without_credentials(url: HttpUrl) -> HttpUrl:
    if url.username or url.password:
        raise ValueError("La URL no puede llevar usuario ni contraseña")
    return url


Url = Annotated[
    HttpUrl,
    UrlConstraints(allowed_schemes=["http", "https"]),
    BeforeValidator(_starts_like_http_url),
    AfterValidator(_without_credentials),
    AfterValidator(_stored_length_within_limit),
]


class OfferCreate(StrictModel):
    title: Title
    company: Company = ""
    url: Url | None = None
    description: Description = ""


class OfferUpdate(AtLeastOneField):
    NULLABLE: ClassVar[frozenset[str]] = frozenset({"url"})

    title: Title | None = None
    company: Company | None = None
    url: Url | None = None
    description: Description | None = None


class OfferOut(BaseModel):
    id: str
    title: str
    company: str
    url: str | None
    description: str
    created_at: str
    updated_at: str


class HistoryOut(BaseModel):
    status: Status
    changed_at: str


class ApplicationOut(BaseModel):
    status: Status
    interview_at: str | None
    # none: aún sin recordatorios; pending: falta sincronizar; synced: al día.
    reminder_sync: ReminderSync
    history: list[HistoryOut]


class RequirementCreate(StrictModel):
    name: SkillName
    kind: RequirementKind


class RequirementOut(BaseModel):
    id: str
    name: str
    kind: RequirementKind
    source: RequirementSource

    @classmethod
    def from_record(cls, record: RequirementRecord) -> "RequirementOut":
        return cls(id=record.id, name=record.name, kind=record.kind, source=record.source)


class AnalysisOut(BaseModel):
    source: RequirementSource
    requirements: list[RequirementOut]


class FitItemOut(BaseModel):
    name: str
    kind: RequirementKind
    status: Literal["met", "partial", "missing"]


class FitOut(BaseModel):
    score: int | None
    items: list[FitItemOut]


class QuestionOut(BaseModel):
    id: str
    question: str
    hint: str | None

    @classmethod
    def from_record(cls, record: QuestionRecord) -> "QuestionOut":
        return cls(id=record.id, question=record.question, hint=record.hint)


class QuestionsOut(BaseModel):
    questions: list[QuestionOut]


class OfferDetailOut(OfferOut):
    application: ApplicationOut
    requirements: list[RequirementOut]
    fit: FitOut
    questions: list[QuestionOut]


class OfferSummaryOut(BaseModel):
    id: str
    title: str
    company: str
    status: Status
    created_at: str
    fit_score: int | None


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}T")


def _iso_text_only(value: object) -> object:
    # Sin esto, un número (4102444800) se aceptaría como marca de tiempo Unix.
    # Ni números ni textos numéricos ("4102444800"): Pydantic los tomaría como marca Unix.
    if value is not None and not (isinstance(value, str) and _ISO_DATE.match(value)):
        raise ValueError("La fecha debe ser un texto ISO 8601 con zona horaria")
    return value


InterviewDate = Annotated[AwareDatetime, BeforeValidator(_iso_text_only)]


class ApplicationUpdate(StrictModel):
    status: Status
    # AwareDatetime: una fecha sin zona horaria ("2099-01-14T10:00:00") se rechaza con 400.
    interview_at: InterviewDate | None = None

    @model_validator(mode="after")
    def _date_only_for_interview(self) -> Self:
        if self.interview_at is None:
            return self
        if self.status != "interview":
            raise ValueError("La fecha solo se indica al pasar a entrevista")
        try:
            # Se guarda en UTC: una fecha extrema (año 9999 con zona negativa) se desborda.
            self.interview_at = self.interview_at.astimezone(UTC)
        except OverflowError as exc:
            raise ValueError("La fecha de la entrevista está fuera de rango") from exc
        return self
