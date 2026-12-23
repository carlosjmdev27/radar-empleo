"""Migraciones versionadas con PRAGMA user_version.

Una migración ya aplicada no se edita nunca: los cambios se añaden como una nueva al final.
"""

import sqlite3

from app.db.connection import transaction

_V1_INITIAL_SCHEMA = """
CREATE TABLE skills (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (length(name) > 0),
    level INTEGER NOT NULL CHECK (level IN (1, 2, 3))
);

CREATE TABLE offers (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(title) > 0),
    company TEXT NOT NULL,
    url TEXT,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE requirements (
    id TEXT PRIMARY KEY,
    offer_id TEXT NOT NULL REFERENCES offers (id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(name) > 0),
    kind TEXT NOT NULL CHECK (kind IN ('required', 'desirable')),
    source TEXT NOT NULL CHECK (source IN ('rules', 'ai', 'manual')),
    UNIQUE (offer_id, name)
);
CREATE INDEX idx_requirements_name ON requirements (name);

CREATE TABLE questions (
    id TEXT PRIMARY KEY,
    offer_id TEXT NOT NULL REFERENCES offers (id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    hint TEXT
);
CREATE INDEX idx_questions_offer ON questions (offer_id);

CREATE TABLE applications (
    id TEXT PRIMARY KEY,
    offer_id TEXT NOT NULL UNIQUE REFERENCES offers (id) ON DELETE CASCADE,
    status TEXT NOT NULL
        CHECK (status IN ('saved', 'sent', 'interview', 'offer_received', 'rejected')),
    interview_at TEXT,
    reminder_sync TEXT NOT NULL DEFAULT 'none'
        CHECK (reminder_sync IN ('none', 'pending', 'synced'))
);

CREATE TABLE status_history (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL REFERENCES applications (id) ON DELETE CASCADE,
    status TEXT NOT NULL
        CHECK (status IN ('saved', 'sent', 'interview', 'offer_received', 'rejected')),
    changed_at TEXT NOT NULL
);
CREATE INDEX idx_status_history_application ON status_history (application_id);
"""

MIGRATIONS: list[str] = [_V1_INITIAL_SCHEMA]


def _statements(script: str) -> list[str]:
    return [statement.strip() for statement in script.split(";") if statement.strip()]


def migrate(conn: sqlite3.Connection) -> None:
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for version, script in enumerate(MIGRATIONS[current:], start=current + 1):
        # executescript() haría COMMIT por su cuenta; sentencia a sentencia queda todo
        # dentro de la misma transacción, versión incluida.
        with transaction(conn):
            for statement in _statements(script):
                conn.execute(statement)
            conn.execute(f"PRAGMA user_version = {int(version)}")
