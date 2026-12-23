"""Cálculo del encaje (0-100) de una oferta con el perfil.

Se cuenta en medios puntos para trabajar solo con enteros: obligatorio vale 4 medios
puntos (2 puntos) y deseable 2 (1 punto). Nivel medio o alto suma el valor entero,
nivel básico la mitad y sin la habilidad, cero. El porcentaje se redondea hacia arriba
en el ,5 (round() de Python redondea al par: 12,5 → 12).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.types import Requirement, RequirementKind

FitStatus = Literal["met", "partial", "missing"]

_WEIGHT_IN_HALF_POINTS: dict[RequirementKind, int] = {"required": 4, "desirable": 2}
_FULL_CREDIT_LEVEL = 2


@dataclass(frozen=True)
class FitItem:
    name: str
    kind: RequirementKind
    status: FitStatus


@dataclass(frozen=True)
class FitResult:
    score: int | None
    items: tuple[FitItem, ...]


def _status_for(level: int | None) -> FitStatus:
    if level is None:
        return "missing"
    return "met" if level >= _FULL_CREDIT_LEVEL else "partial"


def compute_fit(requirements: Sequence[Requirement], skill_levels: Mapping[str, int]) -> FitResult:
    possible = obtained = 0
    items: list[FitItem] = []
    for requirement in requirements:
        weight = _WEIGHT_IN_HALF_POINTS[requirement.kind]
        status = _status_for(skill_levels.get(requirement.name))
        possible += weight
        obtained += {"met": weight, "partial": weight // 2, "missing": 0}[status]
        items.append(FitItem(requirement.name, requirement.kind, status))
    if possible == 0:
        return FitResult(score=None, items=())
    score = (200 * obtained + possible) // (2 * possible)
    return FitResult(score=score, items=tuple(items))
