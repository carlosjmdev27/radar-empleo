"""Consultas de estadísticas. Son las consultas SQL que se enseñan en la entrevista."""

import sqlite3
from typing import Protocol


class StatsRepository(Protocol):
    def missing_requirements(self, limit: int) -> list[tuple[str, int]]: ...
    def applications_by_status(self) -> dict[str, int]: ...


class SqliteStatsRepository:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def missing_requirements(self, limit: int) -> list[tuple[str, int]]:
        # LEFT JOIN + "IS NULL": requisitos sin habilidad del mismo nombre en el perfil.
        # Se cuentan ofertas distintas y se ordena de más a menos pedido.
        rows = self.conn.execute(
            """
            SELECT r.name, COUNT(DISTINCT r.offer_id) AS offers
            FROM requirements r
            LEFT JOIN skills s ON s.name = r.name
            WHERE s.id IS NULL
            GROUP BY r.name
            ORDER BY offers DESC, r.name
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [(row["name"], row["offers"]) for row in rows]

    def applications_by_status(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT status, COUNT(*) AS total FROM applications GROUP BY status"
        ).fetchall()
        return {row["status"]: row["total"] for row in rows}
