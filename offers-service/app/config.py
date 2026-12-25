"""Configuración del servicio, leída de variables de entorno y validada al arrancar."""

from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from app.core.hosts import is_local_host

DEFAULT_DB_PATH = "data/offers.sqlite"
DEFAULT_REMINDERS_URL = "http://127.0.0.1:8001"
DEFAULT_AI_MODEL = "claude-opus-5-6"
INTERNAL_KEY_MIN = 32
EXAMPLE_KEY = "cambia-esta-clave-por-una-larga-y-aleatoria"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    db_path: Path
    # repr=False: la clave no aparece al imprimir la configuración ni en trazas de error.
    internal_api_key: str = Field(repr=False)
    reminders_url: str = DEFAULT_REMINDERS_URL
    ai_enabled: bool = False
    ai_model: str = DEFAULT_AI_MODEL


def _internal_key(environ: Mapping[str, str]) -> str:
    key = environ.get("INTERNAL_API_KEY", "").strip()
    if not key:
        raise SystemExit("INTERNAL_API_KEY es obligatoria")
    if len(key) < INTERNAL_KEY_MIN:
        raise SystemExit(f"INTERNAL_API_KEY debe tener al menos {INTERNAL_KEY_MIN} caracteres")
    if not (key.isascii() and key.isprintable()):
        # Una ñ o un salto de línea romperían la cabecera HTTP más tarde, con un error confuso.
        raise SystemExit("INTERNAL_API_KEY solo puede tener caracteres ASCII imprimibles")
    if key == EXAMPLE_KEY:
        raise SystemExit("INTERNAL_API_KEY tiene el valor de ejemplo")
    return key


def _ai_enabled(environ: Mapping[str, str]) -> bool:
    raw = environ.get("AI_ENABLED", "false").strip().lower()
    if raw not in ("true", "false"):
        raise SystemExit("AI_ENABLED debe ser true o false")
    return raw == "true"


def _reminders_url(environ: Mapping[str, str]) -> str:
    url = _non_empty(environ, "REMINDERS_URL", DEFAULT_REMINDERS_URL)
    if not url.startswith(("http://", "https://")):
        raise SystemExit("REMINDERS_URL debe empezar por http:// o https://")
    parts = urlsplit(url)
    # La clave interna viaja en cada llamada: solo a la propia máquina o a Docker Compose.
    if not is_local_host(parts.netloc) or parts.username is not None:
        raise SystemExit("REMINDERS_URL debe apuntar a esta máquina o a un servicio de Docker")
    return url


def _non_empty(environ: Mapping[str, str], name: str, default: str) -> str:
    value = environ.get(name, default).strip()
    if not value:
        raise SystemExit(f"{name} no puede estar vacío")
    return value


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Los mensajes de error nombran la variable, nunca su valor."""
    return Settings(
        db_path=Path(_non_empty(environ, "OFFERS_DB_PATH", DEFAULT_DB_PATH)),
        internal_api_key=_internal_key(environ),
        reminders_url=_reminders_url(environ),
        ai_enabled=_ai_enabled(environ),
        ai_model=_non_empty(environ, "AI_MODEL", DEFAULT_AI_MODEL),
    )
