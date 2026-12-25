import sqlite3
from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_conn
from app.api.errors import ok
from app.api.schemas import SkillCreate, SkillOut, SkillUpdate
from app.repositories.skills import SqliteSkillRepository
from app.services.skills import SkillService

router = APIRouter(prefix="/api/skills", tags=["skills"])


def get_service(conn: Annotated[sqlite3.Connection, Depends(get_conn)]) -> SkillService:
    return SkillService(conn, SqliteSkillRepository(conn))


Service = Annotated[SkillService, Depends(get_service)]


@router.get("")
def list_skills(service: Service) -> dict[str, object]:
    return ok([SkillOut(**asdict(s)) for s in service.list()])


@router.post("", status_code=201)
def create_skill(body: SkillCreate, service: Service) -> dict[str, object]:
    return ok(SkillOut(**asdict(service.create(body.name, body.level))))


@router.patch("/{skill_id}")
def update_skill(skill_id: UUID, body: SkillUpdate, service: Service) -> dict[str, object]:
    return ok(SkillOut(**asdict(service.update(str(skill_id), body.name, body.level))))


@router.delete("/{skill_id}", status_code=204)
def delete_skill(skill_id: UUID, service: Service) -> Response:
    service.delete(str(skill_id))
    return Response(status_code=204)
