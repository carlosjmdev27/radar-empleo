"""Acceso a datos de los requisitos de cada oferta."""

import sqlite3
from typing import Protocol

from app.repositories.records import RequirementRecord

_SELECT = "SELECT id, offer_id, name, kind, source FROM requirements"
# Obligatorios primero y, dentro de cada tipo, por nombre.
_ORDER = " ORDER BY CASE kind WHEN 'required' THEN 0 ELSE 1 END, name"


class RequirementRepository(Protocol):
    def list_by_offer(self, offer_id: str) -> list[RequirementRecord]: ...
    def list_all(self) -> dict[str, list[RequirementRecord]]: ...
    def get(self, requirement_id: str) -> RequirementRecord | None: ...
    def insert(self, record: RequirementRecord) -> None: ...
    def update(self, record: RequirementRecord) -> None: ...
    def delete(self, requirement_id: str) -> bool: ...
    def delete_automatic(self, offer_id: str) -> None: ...


def _to_record(row: sqlite3.Row) -> RequirementRecord:
    return RequirementRecord(
        id=row["id"],
        offer_id=row["offer_id"],
        name=row["name"],
        kind=row["kind"],
        source=row["source"],
    )


class SqliteRequirementRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def list_by_offer(self, offer_id: str) -> list[RequirementRecord]:
        rows = self.conn.execute(_SELECT + " WHERE offer_id = ?" + _ORDER, (offer_id,)).fetchall()
        return [_to_record(row) for row in rows]

    def list_all(self) -> dict[str, list[RequirementRecord]]:
        """Todos los requisitos agrupados por oferta: una consulta para todo el listado."""
        grouped: dict[str, list[RequirementRecord]] = {}
        for row in self.conn.execute(_SELECT + _ORDER).fetchall():
            grouped.setdefault(row["offer_id"], []).append(_to_record(row))
        return grouped

    def get(self, requirement_id: str) -> RequirementRecord | None:
        row = self.conn.execute(_SELECT + " WHERE id = ?", (requirement_id,)).fetchone()
        return _to_record(row) if row else None

    def insert(self, record: RequirementRecord) -> None:
        self.conn.execute(
            "INSERT INTO requirements (id, offer_id, name, kind, source) VALUES (?, ?, ?, ?, ?)",
            (record.id, record.offer_id, record.name, record.kind, record.source),
        )

    def update(self, record: RequirementRecord) -> None:
        self.conn.execute(
            "UPDATE requirements SET kind = ?, source = ? WHERE id = ?",
            (record.kind, record.source, record.id),
        )

    def delete(self, requirement_id: str) -> bool:
        cursor = self.conn.execute("DELETE FROM requirements WHERE id = ?", (requirement_id,))
        return cursor.rowcount > 0

    def delete_automatic(self, offer_id: str) -> None:
        self.conn.execute(
            "DELETE FROM requirements WHERE offer_id = ? AND source IN ('rules', 'ai')",
            (offer_id,),
        )
