"""Acceso a datos de las ofertas. Todo el SQL de offers vive aquí."""

import sqlite3
from typing import Protocol

from app.core.applications import Status
from app.repositories.records import OfferRecord

_COLUMNS = "id, title, company, url, description, created_at, updated_at"


class OfferRepository(Protocol):
    def list_with_status(self) -> list[tuple[OfferRecord, Status]]: ...
    def get(self, offer_id: str) -> OfferRecord | None: ...
    def insert(self, record: OfferRecord) -> None: ...
    def update(self, record: OfferRecord) -> None: ...
    def delete(self, offer_id: str) -> bool: ...


def _to_record(row: sqlite3.Row) -> OfferRecord:
    return OfferRecord(**{key: row[key] for key in row.keys()})  # noqa: SIM118


class SqliteOfferRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def list_with_status(self) -> list[tuple[OfferRecord, Status]]:
        # Una sola consulta: oferta y estado salen de la misma lectura, sin huecos entre ambas.
        rows = self.conn.execute(
            "SELECT o.id, o.title, o.company, o.url, o.description, o.created_at, o.updated_at,"
            " a.status FROM offers o JOIN applications a ON a.offer_id = o.id"
            " ORDER BY o.created_at DESC, o.rowid DESC"
        ).fetchall()
        return [(OfferRecord(*(row[i] for i in range(7))), row["status"]) for row in rows]

    def get(self, offer_id: str) -> OfferRecord | None:
        row = self.conn.execute(
            f"SELECT {_COLUMNS} FROM offers WHERE id = ?",  # noqa: S608
            (offer_id,),
        ).fetchone()
        return _to_record(row) if row else None

    def insert(self, record: OfferRecord) -> None:
        self.conn.execute(
            f"INSERT INTO offers ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
            (
                record.id,
                record.title,
                record.company,
                record.url,
                record.description,
                record.created_at,
                record.updated_at,
            ),
        )

    def update(self, record: OfferRecord) -> None:
        self.conn.execute(
            "UPDATE offers SET title = ?, company = ?, url = ?, description = ?, updated_at = ?"
            " WHERE id = ?",
            (
                record.title,
                record.company,
                record.url,
                record.description,
                record.updated_at,
                record.id,
            ),
        )

    def delete(self, offer_id: str) -> bool:
        return self.conn.execute("DELETE FROM offers WHERE id = ?", (offer_id,)).rowcount > 0
