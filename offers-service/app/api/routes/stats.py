import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_conn
from app.api.errors import ok
from app.repositories.stats import SqliteStatsRepository
from app.services.stats import StatsService

router = APIRouter(prefix="/api/stats", tags=["stats"])


def get_service(conn: Annotated[sqlite3.Connection, Depends(get_conn)]) -> StatsService:
    return StatsService(SqliteStatsRepository(conn))


@router.get("")
def get_stats(service: Annotated[StatsService, Depends(get_service)]) -> dict[str, object]:
    stats = service.get()
    return ok(
        {
            "missing_requirements": [
                {"name": name, "offers": offers} for name, offers in stats.missing_requirements
            ],
            "applications_by_status": stats.applications_by_status,
        }
    )
