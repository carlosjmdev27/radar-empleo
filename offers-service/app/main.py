"""Punto de entrada:
uvicorn --factory app.main:create_app --env-file .env --host 127.0.0.1 --port 8000
"""

import logging
import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anthropic
from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import (
    BodySizeLimitMiddleware,
    LocalHostOnlyMiddleware,
    SecurityHeadersMiddleware,
)
from app.api.routes import (
    applications,
    health,
    offers,
    questions,
    reminder_sync,
    requirements,
    skills,
    stats,
)
from app.clients.ai import AiClient, AnthropicAiClient
from app.clients.reminders import HttpRemindersClient, RemindersClient
from app.config import Settings, load_settings
from app.db.connection import connect
from app.db.migrations import migrate
from app.limits import AI_TIMEOUT_SECONDS, MAX_BODY_BYTES

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    reminders: RemindersClient | None = None,
    ai: AiClient | None = None,
) -> FastAPI:
    """Los tests pasan clientes falsos; en producción se crean los reales.

    La IA solo se crea con AI_ENABLED=true (por defecto false: la app cuesta 0).
    """
    settings = settings or load_settings(os.environ)
    _prepare_database(settings)
    own_client = None
    if reminders is None:
        own_client = HttpRemindersClient(settings.reminders_url, settings.internal_api_key)
        reminders = own_client
    client: RemindersClient = reminders
    # Uno por proceso: serializa las llamadas a reminders-service (sincronizar y borrar).
    sync_lock = threading.RLock()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _retry_pending_at_startup(settings, client, sync_lock)
        yield
        if own_client is not None:
            own_client.close()

    app = FastAPI(title="Radar de empleo · offers-service", lifespan=lifespan)
    app.state.settings = settings
    app.state.reminders = client
    app.state.sync_lock = sync_lock
    app.state.ai = ai if ai is not None else _build_ai(settings)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(skills.router)
    app.include_router(offers.router)
    app.include_router(requirements.router)
    app.include_router(applications.router)
    app.include_router(stats.router)
    app.include_router(reminder_sync.router)
    app.include_router(questions.router)
    # El último en añadirse es el más externo: las cabeceras cubren también el 413.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_BODY_BYTES)
    app.add_middleware(SecurityHeadersMiddleware)
    # El último añadido es el primero en ejecutarse: el Host se mira antes que nada.
    app.add_middleware(LocalHostOnlyMiddleware)
    return app


def _build_ai(settings: Settings) -> AiClient | None:
    if not settings.ai_enabled:
        return None
    # La credencial la toma el SDK del entorno (ANTHROPIC_API_KEY) o del login de `ant`.
    # Un solo reintento: con 60 s de límite, los 2 por defecto harían esperar ~3 min a las reglas.
    client = anthropic.Anthropic(timeout=AI_TIMEOUT_SECONDS, max_retries=1)
    return AnthropicAiClient(settings.ai_model, client)


def _prepare_database(settings: Settings) -> None:
    conn = connect(settings.db_path)
    try:
        migrate(conn)
    finally:
        conn.close()


def _retry_pending_at_startup(
    settings: Settings, reminders: RemindersClient, lock: threading.RLock
) -> None:
    """Un fallo aquí nunca impide arrancar: lo pendiente se reintentará más tarde."""
    conn = connect(settings.db_path)
    try:
        summary = reminder_sync.build_sync_service(conn, reminders, lock).retry_pending()
        if summary.failed:
            logger.warning("Recordatorios pendientes: reminders-service no responde")
    except Exception:
        logger.exception("No se pudieron reintentar los recordatorios pendientes")
    finally:
        conn.close()
