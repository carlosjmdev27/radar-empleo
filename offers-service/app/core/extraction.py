"""Extracción de requisitos por reglas: busca el catálogo de tecnologías en el texto.

Reglas de deseables, línea a línea:
- Un marcador ("se valora", "deseable"...) sin nada detrás salvo puntuación ("Se valora:")
  es un encabezado: las líneas siguientes son deseables, hasta una línea vacía (si el bloque
  ya tiene contenido) o una línea de requisitos obligatorios.
- Cualquier otro marcador solo afecta a su línea: a las tecnologías que van detrás o, si no
  hay ninguna, a la inmediatamente anterior ("Docker (valorable)"). Así "- Se valora inglés"
  no convierte en deseable el resto de la lista.
- Si una tecnología aparece como obligatoria y como deseable, queda obligatoria.
"""

import re

from app.core.catalog import CATALOG
from app.core.normalize import normalize_text
from app.core.types import Requirement, RequirementKind

_DESIRABLE_MARKERS = re.compile(
    r"\b(se valora|se valorara|valoraremos|valorables?|deseables?|suman|sumara)\b"
)
_REQUIRED_MARKERS = re.compile(r"\b(requisitos?|imprescindibles?|obligatori[oa]s?)\b")
_HEADING_TAIL = re.compile(r"[\s:.\-]*")

_ALIAS_TO_CANONICAL = {alias: name for name, aliases in CATALOG.items() for alias in aliases}
# Los alias más largos primero, para que "node.js" gane a "node".
_ALIASES_BY_LENGTH = sorted(_ALIAS_TO_CANONICAL, key=len, reverse=True)
_TECHNOLOGY = re.compile(
    r"(?<![a-z0-9])(" + "|".join(re.escape(a) for a in _ALIASES_BY_LENGTH) + r")(?![a-z0-9])"
)


def _inline_desirable(matches: list[re.Match[str]], marker: re.Match[str]) -> list[re.Match[str]]:
    after = [m for m in matches if m.start() >= marker.end()]
    if after:
        return after
    before = [m for m in matches if m.end() <= marker.start()]
    return before[-1:]


def extract_requirements(text: str) -> list[Requirement]:
    found: dict[str, RequirementKind] = {}
    block_open = block_has_content = False
    for line in normalize_text(text).splitlines():
        if not line.strip():
            block_open = block_open and not block_has_content
            continue
        if _REQUIRED_MARKERS.search(line):
            block_open = False
        matches = list(_TECHNOLOGY.finditer(line))
        marker = _DESIRABLE_MARKERS.search(line)
        if block_open:
            desirable = matches
            block_has_content = True
        elif marker:
            desirable = _inline_desirable(matches, marker)
            if _HEADING_TAIL.fullmatch(line[marker.end() :]):
                block_open, block_has_content = True, False
        else:
            desirable = []
        for match in matches:
            name = _ALIAS_TO_CANONICAL[match.group(1)]
            if match in desirable:
                found.setdefault(name, "desirable")
            else:
                found[name] = "required"
    return [Requirement(name, kind) for name, kind in sorted(found.items())]
