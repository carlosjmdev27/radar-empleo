"""Acceso a datos de candidaturas y su historial de estados."""

import sqlite3
from typing import Protocol

from app.repositories.records import ApplicationRecord, HistoryRecord, ReminderSync


class ApplicationRepository(Protocol):
    def get_by_offer(self, offer_id: str) -> ApplicationRecord | None: ...
    def insert(self, record: ApplicationRecord) -> None: ...
    def update(self, record: ApplicationRecord) -> None: ...
    def add_history(self, record: HistoryRecord) -> None: ...
    def history(self, application_id: str) -> list[HistoryRecord]: ...
    def get(self, application_id: str) -> ApplicationRecord | None: ...
    def list_pending_sync(self) -> list[str]: ...
    def last_change(self, application_id: str) -> str | None: ...
    def set_sync(self, application_id: str, value: ReminderSync) -> None: ...


def _to_application(row: sqlite3.Row) -> ApplicationRecord:
    return ApplicationRecord(
        id=row["id"],
        offer_id=row["offer_id"],
        status=row["status"],
        interview_at=row["interview_at"],
        reminder_sync=row["reminder_sync"],
    )


class SqliteApplicationRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def get_by_offer(self, offer_id: str) -> ApplicationRecord | None:
        row = self.conn.execute(
            "SELECT id, offer_id, status, interview_at, reminder_sync"
            " FROM applications WHERE offer_id = ?",
            (offer_id,),
        ).fetchone()
        return _to_application(row) if row else None

    def get(self, application_id: str) -> ApplicationRecord | None:
        row = self.conn.execute(
            "SELECT id, offer_id, status, interview_at, reminder_sync"
            " FROM applications WHERE id = ?",
            (application_id,),
        ).fetchone()
        return _to_application(row) if row else None

    def list_pending_sync(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT id FROM applications WHERE reminder_sync = 'pending' ORDER BY rowid"
        ).fetchall()
        return [row["id"] for row in rows]

    def last_change(self, application_id: str) -> str | None:
        """Momento del último cambio de estado (el del historial), en ISO 8601."""
        row = self.conn.execute(
            "SELECT changed_at FROM status_history WHERE application_id = ?"
            " ORDER BY changed_at DESC, rowid DESC LIMIT 1",
            (application_id,),
        ).fetchone()
        return row["changed_at"] if row else None

    def set_sync(self, application_id: str, value: ReminderSync) -> None:
        self.conn.execute(
            "UPDATE applications SET reminder_sync = ? WHERE id = ?", (value, application_id)
        )

    def insert(self, record: ApplicationRecord) -> None:
        self.conn.execute(
            "INSERT INTO applications (id, offer_id, status, interview_at, reminder_sync)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                record.id,
                record.offer_id,
                record.status,
                record.interview_at,
                record.reminder_sync,
            ),
        )

    def update(self, record: ApplicationRecord) -> None:
        self.conn.execute(
            "UPDATE applications SET status = ?, interview_at = ?, reminder_sync = ? WHERE id = ?",
            (record.status, record.interview_at, record.reminder_sync, record.id),
        )

    def add_history(self, record: HistoryRecord) -> None:
        self.conn.execute(
            "INSERT INTO status_history (id, application_id, status, changed_at)"
            " VALUES (?, ?, ?, ?)",
            (record.id, record.application_id, record.status, record.changed_at),
        )

    def history(self, application_id: str) -> list[HistoryRecord]:
        rows = self.conn.execute(
            "SELECT id, application_id, status, changed_at FROM status_history"
            " WHERE application_id = ? ORDER BY changed_at, rowid",
            (application_id,),
        ).fetchall()
        return [
            HistoryRecord(
                id=row["id"],
                application_id=row["application_id"],
                status=row["status"],
                changed_at=row["changed_at"],
            )
            for row in rows
        ]
