"""Configuración del servicio, leída de variables de entorno y validada al arrancar."""

from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict

DEFAULT_DB_PATH = "data/offers.sqlite"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    db_path: Path


def load_settings(environ: Mapping[str, str]) -> Settings:
    raw_path = environ.get("OFFERS_DB_PATH", DEFAULT_DB_PATH).strip()
    if not raw_path:
        raise SystemExit("OFFERS_DB_PATH no puede estar vacío")
    return Settings(db_path=Path(raw_path))
