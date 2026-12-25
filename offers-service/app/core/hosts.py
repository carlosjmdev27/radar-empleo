"""Qué nombres de máquina cuentan como locales (Python puro)."""

_LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})


def _hostname(host: str) -> str:
    """Quita el puerto: "localhost:8000" → "localhost"; "[::1]:8000" → "::1"."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[1 : host.find("]")] if "]" in host else ""
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def is_local_host(host: str) -> bool:
    """La propia máquina o un nombre sin puntos, que solo existe en una red local como la de
    Docker Compose ("reminders-service"). Un dominio con puntos o una IP de otra máquina, no."""
    name = _hostname(host)
    if name in _LOOPBACK:
        return True
    return name != "" and "." not in name and ":" not in name
