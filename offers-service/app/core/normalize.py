"""Normalización de textos y nombres de habilidades (Python puro)."""

import re
import unicodedata

from app.core.catalog import CATALOG

_WHITESPACE = re.compile(r"\s+")
_ALIAS_TO_CANONICAL = {
    alias: canonical for canonical, aliases in CATALOG.items() for alias in aliases
}


def normalize_text(text: str) -> str:
    """Minúsculas y sin tildes. Conserva saltos de línea y puntuación.

    NFKD va antes de lower(): así "ℙython" pasa a "Python" y después a "python".
    """
    decomposed = unicodedata.normalize("NFKD", text).lower()
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def normalize_skill(name: str) -> str:
    """Nombre canónico si es un alias conocido; si no, el texto limpio.

    Cualquier espacio en blanco (también saltos de línea) cuenta como un espacio, y se quitan
    los caracteres de control e invisibles (categorías Unicode C*).
    """
    # Primero se quitan los invisibles (sin tocar los espacios) y después se juntan los espacios:
    # al revés, "node \u200b js" quedaría con dos espacios y no se reconocería.
    visible = "".join(
        char
        for char in normalize_text(name)
        if char.isspace() or not unicodedata.category(char).startswith("C")
    )
    cleaned = _WHITESPACE.sub(" ", visible).strip()
    return _ALIAS_TO_CANONICAL.get(cleaned, cleaned)
