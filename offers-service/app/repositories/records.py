"""Filas de la base de datos tal como las devuelven los repositorios."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SkillRecord:
    id: str
    name: str
    level: int
