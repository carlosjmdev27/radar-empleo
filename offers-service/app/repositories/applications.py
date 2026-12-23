"""Acceso a datos de candidaturas y su historial de estados."""

import sqlite3
from typing import Protocol

from app.core.applications import Status
from app.repositories.records import ApplicationRecord, HistoryRecord


class ApplicationRepository(Protocol):
    def get_by_offer(self, offer_id: str) -> ApplicationRecord | None: ...
    def insert(self, record: ApplicationRecord) -> None: ...
    def update(self, record: ApplicationRecord) -> None: ...
    def add_history(self, record: HistoryRecord) -> None: ...
    def history(self, application_id: str) -> list[HistoryRecord]: ...
    def status_by_offer(self) -> dict[str, Status]: ...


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

    def status_by_offer(self) -> dict[str, Status]:
        rows = self.conn.execute("SELECT offer_id, status FROM applications").fetchall()
        return {row["offer_id"]: row["status"] for row in rows}
