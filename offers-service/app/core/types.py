"""Tipos compartidos del núcleo."""

from dataclasses import dataclass
from typing import Literal

RequirementKind = Literal["required", "desirable"]


@dataclass(frozen=True)
class Requirement:
    name: str
    kind: RequirementKind
