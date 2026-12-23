"""Esquemas de entrada y salida de la API (validación en frontera con Pydantic)."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.limits import SKILL_NAME_MAX

SkillName = Annotated[str, Field(min_length=1, max_length=SKILL_NAME_MAX)]
Level = Literal[1, 2, 3]


class StrictModel(BaseModel):
    """Rechaza campos desconocidos y recorta los espacios de los textos."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AtLeastOneField(StrictModel):
    @model_validator(mode="after")
    def _not_empty(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Indica al menos un campo")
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
