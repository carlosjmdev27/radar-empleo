"""Casos de uso del perfil de habilidades."""

import uuid
from dataclasses import replace

from app.core.normalize import normalize_skill
from app.repositories.records import SkillRecord
from app.repositories.skills import SkillRepository
from app.services.errors import BusinessRuleError, NotFoundError


class SkillService:
    def __init__(self, repo: SkillRepository) -> None:
        self.repo = repo

    def list(self) -> list[SkillRecord]:
        return self.repo.list()

    def create(self, name: str, level: int) -> SkillRecord:
        normalized = normalize_skill(name)
        self._ensure_name_free(normalized)
        record = SkillRecord(id=str(uuid.uuid4()), name=normalized, level=level)
        self.repo.insert(record)
        return record

    def update(self, skill_id: str, name: str | None, level: int | None) -> SkillRecord:
        record = self._get(skill_id)
        if name is not None:
            normalized = normalize_skill(name)
            if normalized != record.name:
                self._ensure_name_free(normalized)
            record = replace(record, name=normalized)
        if level is not None:
            record = replace(record, level=level)
        self.repo.update(record)
        return record

    def delete(self, skill_id: str) -> None:
        if not self.repo.delete(skill_id):
            raise _not_found()

    def _get(self, skill_id: str) -> SkillRecord:
        record = self.repo.get(skill_id)
        if record is None:
            raise _not_found()
        return record

    def _ensure_name_free(self, name: str) -> None:
        if self.repo.get_by_name(name) is not None:
            raise BusinessRuleError("SKILL_ALREADY_EXISTS", f"Ya tienes la habilidad '{name}'")


def _not_found() -> NotFoundError:
    return NotFoundError("SKILL_NOT_FOUND", "La habilidad no existe")
