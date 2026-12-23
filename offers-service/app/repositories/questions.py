"""Acceso a datos de las preguntas de entrevista de cada oferta."""

import sqlite3
from typing import Protocol

from app.repositories.records import QuestionRecord


class QuestionRepository(Protocol):
    def list_by_offer(self, offer_id: str) -> list[QuestionRecord]: ...
    def replace_for_offer(self, offer_id: str, items: list[QuestionRecord]) -> None: ...


class SqliteQuestionRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def list_by_offer(self, offer_id: str) -> list[QuestionRecord]:
        # rowid conserva el orden en que llegaron.
        rows = self.conn.execute(
            "SELECT id, offer_id, question, hint FROM questions WHERE offer_id = ? ORDER BY rowid",
            (offer_id,),
        ).fetchall()
        return [QuestionRecord(r["id"], r["offer_id"], r["question"], r["hint"]) for r in rows]

    def replace_for_offer(self, offer_id: str, items: list[QuestionRecord]) -> None:
        """Debe llamarse dentro de una transacción: borra las anteriores y guarda las nuevas."""
        self.conn.execute("DELETE FROM questions WHERE offer_id = ?", (offer_id,))
        self.conn.executemany(
            "INSERT INTO questions (id, offer_id, question, hint) VALUES (?, ?, ?, ?)",
            [(q.id, q.offer_id, q.question, q.hint) for q in items],
        )
