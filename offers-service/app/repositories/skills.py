"""Acceso a datos del perfil de habilidades. Todo el SQL de skills vive aquí."""

import sqlite3
from typing import Protocol

from app.repositories.records import SkillRecord


class SkillRepository(Protocol):
    def list(self) -> list[SkillRecord]: ...
    def get(self, skill_id: str) -> SkillRecord | None: ...
    def get_by_name(self, name: str) -> SkillRecord | None: ...
    def insert(self, record: SkillRecord) -> None: ...
    def update(self, record: SkillRecord) -> None: ...
    def delete(self, skill_id: str) -> bool: ...
    def levels_by_name(self) -> dict[str, int]: ...


def _to_record(row: sqlite3.Row) -> SkillRecord:
    return SkillRecord(id=row["id"], name=row["name"], level=row["level"])


class SqliteSkillRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def list(self) -> list[SkillRecord]:
        rows = self.conn.execute("SELECT id, name, level FROM skills ORDER BY name").fetchall()
        return [_to_record(row) for row in rows]

    def get(self, skill_id: str) -> SkillRecord | None:
        row = self.conn.execute(
            "SELECT id, name, level FROM skills WHERE id = ?", (skill_id,)
        ).fetchone()
        return _to_record(row) if row else None

    def get_by_name(self, name: str) -> SkillRecord | None:
        row = self.conn.execute(
            "SELECT id, name, level FROM skills WHERE name = ?", (name,)
        ).fetchone()
        return _to_record(row) if row else None

    def insert(self, record: SkillRecord) -> None:
        self.conn.execute(
            "INSERT INTO skills (id, name, level) VALUES (?, ?, ?)",
            (record.id, record.name, record.level),
        )

    def update(self, record: SkillRecord) -> None:
        self.conn.execute(
            "UPDATE skills SET name = ?, level = ? WHERE id = ?",
            (record.name, record.level, record.id),
        )

    def delete(self, skill_id: str) -> bool:
        return self.conn.execute("DELETE FROM skills WHERE id = ?", (skill_id,)).rowcount > 0

    def levels_by_name(self) -> dict[str, int]:
        rows = self.conn.execute("SELECT name, level FROM skills").fetchall()
        return {row["name"]: row["level"] for row in rows}
