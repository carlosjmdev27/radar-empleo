"""Punto de entrada:
uvicorn --factory app.main:create_app --env-file .env --host 127.0.0.1 --port 8000
"""

import os

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.middleware import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from app.api.routes import applications, health, offers, requirements, skills, stats
from app.config import Settings, load_settings
from app.db.connection import connect
from app.db.migrations import migrate
from app.limits import MAX_BODY_BYTES


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings(os.environ)
    _prepare_database(settings)
    app = FastAPI(title="Radar de empleo · offers-service")
    app.state.settings = settings
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(skills.router)
    app.include_router(offers.router)
    app.include_router(requirements.router)
    app.include_router(applications.router)
    app.include_router(stats.router)
    # El último en añadirse es el más externo: las cabeceras cubren también el 413.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_BODY_BYTES)
    app.add_middleware(SecurityHeadersMiddleware)
    return app


def _prepare_database(settings: Settings) -> None:
    conn = connect(settings.db_path)
    try:
        migrate(conn)
    finally:
        conn.close()
