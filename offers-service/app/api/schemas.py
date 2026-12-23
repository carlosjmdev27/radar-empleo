"""Esquemas de entrada y salida de la API (validación en frontera con Pydantic)."""

from typing import Annotated, ClassVar, Literal, Self

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.core.normalize import normalize_skill
from app.limits import SKILL_NAME_MAX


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
