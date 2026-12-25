"""Mensajes de validación en español: Pydantic los da en inglés ("Field required")."""

from collections.abc import Mapping

_FIXED = {
    "missing": "Campo obligatorio",
    "extra_forbidden": "Campo no permitido",
    "string_type": "Debe ser un texto",
    "int_type": "Debe ser un número entero",
    "int_parsing": "Debe ser un número entero",
    "bool_type": "Debe ser true o false",
    "bool_parsing": "Debe ser true o false",
    "url_parsing": "URL no válida",
    "url_scheme": "La URL debe empezar por http:// o https://",
    "url_syntax_violation": "URL no válida",
    "uuid_parsing": "Identificador no válido",
    "uuid_type": "Identificador no válido",
    "timezone_aware": "La fecha debe incluir la zona horaria",
    "datetime_parsing": "Fecha no válida: usa el formato ISO 8601",
    "datetime_from_date_parsing": "Fecha no válida: usa el formato ISO 8601",
    "datetime_type": "Fecha no válida: usa el formato ISO 8601",
    "json_invalid": "El cuerpo no es un JSON válido",
    "model_type": "Formato no válido",
    "model_attributes_type": "Formato no válido",
    "dict_type": "Formato no válido",
}
_FALLBACK = "Valor no válido"


def spanish_message(error: Mapping[str, object]) -> str:
    kind = str(error.get("type", ""))
    raw_ctx = error.get("ctx")
    ctx: Mapping[str, object] = raw_ctx if isinstance(raw_ctx, Mapping) else {}
    if kind in ("value_error", "assertion_error"):
        # Nuestros validadores ya escriben en español; Pydantic solo añade "Value error, ".
        message = str(error.get("msg", _FALLBACK))
        return message.removeprefix("Value error, ").removeprefix("Assertion failed, ")
    if kind == "string_too_short":
        return "No puede estar vacío" if ctx.get("min_length") == 1 else _FALLBACK
    if kind == "string_too_long":
        return f"No puede superar {ctx.get('max_length')} caracteres"
    if kind == "literal_error":
        return f"Debe ser uno de: {str(ctx.get('expected', '')).replace(' or ', ' o ')}"
    return _FIXED.get(kind, _FALLBACK)
