"""Casos de uso del perfil de habilidades."""

import sqlite3
import uuid
from dataclasses import replace

from app.core.normalize import normalize_skill
from app.db.connection import transaction
from app.repositories.records import SkillRecord
from app.repositories.skills import SkillRepository
from app.services.errors import BusinessRuleError, NotFoundError


class SkillService:
    def __init__(self, conn: sqlite3.Connection, repo: SkillRepository) -> None:
        self.conn = conn
        self.repo = repo

    def list(self) -> list[SkillRecord]:
        return self.repo.list()

    def create(self, name: str, level: int) -> SkillRecord:
        normalized = normalize_skill(name)
        self._ensure_name_free(normalized)
        record = SkillRecord(id=str(uuid.uuid4()), name=normalized, level=level)
        try:
            self.repo.insert(record)
        except sqlite3.IntegrityError as exc:
            raise _duplicate(normalized) from exc
        return record

    def update(self, skill_id: str, name: str | None, level: int | None) -> SkillRecord:
        # Leer, comprobar el nombre y escribir sin que otra petición cambie nada en medio.
        with transaction(self.conn):
            return self._update(skill_id, name, level)

    def _update(self, skill_id: str, name: str | None, level: int | None) -> SkillRecord:
        record = self._get(skill_id)
        if name is not None:
            normalized = normalize_skill(name)
            if normalized != record.name:
                self._ensure_name_free(normalized)
            record = replace(record, name=normalized)
        if level is not None:
            record = replace(record, level=level)
        try:
            self.repo.update(record)
        except sqlite3.IntegrityError as exc:
            raise _duplicate(record.name) from exc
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
            raise _duplicate(name)


def _duplicate(name: str) -> BusinessRuleError:
    # La comprobación previa da un mensaje claro; la restricción UNIQUE cubre dos peticiones
    # simultáneas que pasen ambas la comprobación.
    return BusinessRuleError("SKILL_ALREADY_EXISTS", f"Ya tienes la habilidad '{name}'")


def _not_found() -> NotFoundError:
    return NotFoundError("SKILL_NOT_FOUND", "La habilidad no existe")
