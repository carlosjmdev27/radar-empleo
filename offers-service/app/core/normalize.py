"""Normalización de textos y nombres de habilidades (Python puro)."""

import re
import unicodedata

from app.core.catalog import CATALOG

_SPACES = re.compile(r"[ \t]+")
_ALIAS_TO_CANONICAL = {
    alias: canonical for canonical, aliases in CATALOG.items() for alias in aliases
}


def normalize_text(text: str) -> str:
    """Minúsculas y sin tildes. Conserva saltos de línea y puntuación."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def normalize_skill(name: str) -> str:
    """Nombre canónico si es un alias conocido; si no, el texto limpio."""
    cleaned = _SPACES.sub(" ", normalize_text(name)).strip()
    return _ALIAS_TO_CANONICAL.get(cleaned, cleaned)
