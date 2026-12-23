"""Estadísticas: requisitos que más faltan y candidaturas por estado."""

from dataclasses import dataclass

from app.core.applications import STATUSES, Status
from app.limits import STATS_TOP
from app.repositories.stats import StatsRepository


@dataclass(frozen=True)
class Stats:
    missing_requirements: list[tuple[str, int]]
    applications_by_status: dict[Status, int]


class StatsService:
    def __init__(self, repo: StatsRepository) -> None:
        self.repo = repo

    def get(self) -> Stats:
        counts = self.repo.applications_by_status()
        # Todos los estados aparecen, con 0 si no hay ninguna candidatura en él.
        by_status = {status: counts.get(status, 0) for status in STATUSES}
        return Stats(self.repo.missing_requirements(STATS_TOP), by_status)
