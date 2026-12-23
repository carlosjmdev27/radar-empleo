import sqlite3
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_ai, get_conn
from app.api.errors import ok
from app.api.schemas import AnalysisOut, RequirementCreate, RequirementOut
from app.clients.ai import AiClient
from app.repositories.offers import SqliteOfferRepository
from app.repositories.requirements import SqliteRequirementRepository
from app.services.requirements import RequirementService

router = APIRouter(prefix="/api/offers/{offer_id}", tags=["requirements"])


def get_service(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    ai: Annotated[AiClient | None, Depends(get_ai)],
) -> RequirementService:
    return RequirementService(
        conn, SqliteOfferRepository(conn), SqliteRequirementRepository(conn), ai
    )


Service = Annotated[RequirementService, Depends(get_service)]


@router.post("/analysis")
def analyze(offer_id: UUID, service: Service) -> dict[str, object]:
    result = service.analyze(str(offer_id))
    requirements = [RequirementOut.from_record(r) for r in result.requirements]
    return ok(AnalysisOut(source=result.source, requirements=requirements))


@router.post("/requirements", status_code=201)
def add_requirement(offer_id: UUID, body: RequirementCreate, service: Service) -> dict[str, object]:
    record = service.add_manual(str(offer_id), body.name, body.kind)
    return ok(RequirementOut.from_record(record))


@router.delete("/requirements/{requirement_id}", status_code=204)
def remove_requirement(offer_id: UUID, requirement_id: UUID, service: Service) -> Response:
    service.remove(str(offer_id), str(requirement_id))
    return Response(status_code=204)
