"""Extracción de requisitos por reglas: busca el catálogo de tecnologías en el texto.

Regla de deseables: tras un marcador ("se valora", "deseable"...) todo lo que sigue en esa
línea y en las siguientes es deseable, hasta una línea vacía o una línea de requisitos
obligatorios. Si una tecnología aparece como obligatoria y como deseable, queda obligatoria.
"""

import re

from app.core.catalog import CATALOG
from app.core.normalize import normalize_text
from app.core.types import Requirement, RequirementKind

_DESIRABLE_MARKERS = re.compile(r"se valora|valorable|deseable|suman|sumara")
_REQUIRED_MARKERS = re.compile(r"requisitos|imprescindible|obligatorio")

_ALIAS_TO_CANONICAL = {alias: name for name, aliases in CATALOG.items() for alias in aliases}
# Los alias más largos primero, para que "node.js" gane a "node".
_ALIASES_BY_LENGTH = sorted(_ALIAS_TO_CANONICAL, key=len, reverse=True)
_TECHNOLOGY = re.compile(
    r"(?<![a-z0-9])(" + "|".join(re.escape(a) for a in _ALIASES_BY_LENGTH) + r")(?![a-z0-9])"
)


def extract_requirements(text: str) -> list[Requirement]:
    found: dict[str, RequirementKind] = {}
    in_desirable_block = False
    for line in normalize_text(text).splitlines():
        if not line.strip() or _REQUIRED_MARKERS.search(line):
            in_desirable_block = False
        marker = _DESIRABLE_MARKERS.search(line)
        desirable_from = 0 if in_desirable_block else (marker.end() if marker else None)
        for match in _TECHNOLOGY.finditer(line):
            name = _ALIAS_TO_CANONICAL[match.group(1)]
            is_desirable = desirable_from is not None and match.start() >= desirable_from
            if not is_desirable:
                found[name] = "required"
            else:
                found.setdefault(name, "desirable")
        if marker:
            in_desirable_block = True
    return [Requirement(name, kind) for name, kind in sorted(found.items())]
