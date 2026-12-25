"""Extracción de requisitos por reglas: busca el catálogo de tecnologías en el texto.

Reglas de deseables, línea a línea:
- Un marcador ("se valora", "deseable"...) sin nada detrás salvo puntuación ("Se valora:")
  es un encabezado: las líneas siguientes son deseables, hasta una línea vacía (si el bloque
  ya tiene contenido) o una línea de requisitos obligatorios.
- Cualquier otro marcador solo afecta a su línea: a las tecnologías que van detrás o, si no
  hay ninguna, a la inmediatamente anterior ("Docker (valorable)"). Así "- Se valora inglés"
  no convierte en deseable el resto de la lista.
- Un marcador de obligatorio detrás del de deseable corta su efecto: en "Se valora Docker,
  aunque es imprescindible Python", Python es obligatorio.
- Un encabezado de otra sección ("Tu día a día:") también cierra el bloque de deseables.
- Si una tecnología aparece como obligatoria y como deseable, queda obligatoria.

Alias ambiguos ("express"): solo cuentan si hay otra tecnología en la misma línea, para no
confundir "envío express" con el framework. Tras un punto no hay alias: "Vue.js" no es "js".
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
_SECTION_HEADING = re.compile(r"[^:]+:\s*")
_AMBIGUOUS_ALIASES = frozenset({"express"})

_ALIAS_TO_CANONICAL = {alias: name for name, aliases in CATALOG.items() for alias in aliases}
# Los alias más largos primero, para que "node.js" gane a "node".
_ALIASES_BY_LENGTH = sorted(_ALIAS_TO_CANONICAL, key=len, reverse=True)
_TECHNOLOGY = re.compile(
    r"(?<![a-z0-9.])(" + "|".join(re.escape(a) for a in _ALIASES_BY_LENGTH) + r")(?![a-z0-9])"
)


def _technologies(line: str) -> list[re.Match[str]]:
    matches = list(_TECHNOLOGY.finditer(line))
    clear = {
        _ALIAS_TO_CANONICAL[m.group(1)] for m in matches if m.group(1) not in _AMBIGUOUS_ALIASES
    }
    if clear:
        return matches
    return [m for m in matches if m.group(1) not in _AMBIGUOUS_ALIASES]


def _inline_desirable(
    line: str, matches: list[re.Match[str]], marker: re.Match[str]
) -> list[re.Match[str]]:
    required = _REQUIRED_MARKERS.search(line, marker.end())
    end = required.start() if required else len(line)
    after = [m for m in matches if marker.end() <= m.start() < end]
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
        matches = _technologies(line)
        marker = _DESIRABLE_MARKERS.search(line)
        if _REQUIRED_MARKERS.search(line) or (
            not matches and not marker and _SECTION_HEADING.fullmatch(line)
        ):
            block_open = False
        if block_open:
            desirable = matches
            block_has_content = True
        elif marker:
            desirable = _inline_desirable(line, matches, marker)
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
