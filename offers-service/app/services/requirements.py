"""Casos de uso de los requisitos: análisis por reglas y correcciones manuales."""

import logging
import sqlite3
import uuid
from dataclasses import dataclass, replace
from typing import Literal

from app.clients.ai import AiClient, AiUnavailable
from app.core.extraction import extract_requirements
from app.core.normalize import normalize_skill
from app.core.types import Requirement, RequirementKind
from app.db.connection import transaction
from app.repositories.offers import OfferRepository
from app.repositories.records import RequirementRecord
from app.repositories.requirements import RequirementRepository
from app.services.errors import BusinessRuleError, NotFoundError
from app.services.offers import offer_not_found

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalysisResult:
    source: Literal["rules", "ai"]
    requirements: list[RequirementRecord]


class RequirementService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        offers: OfferRepository,
        requirements: RequirementRepository,
        ai: AiClient | None = None,
    ) -> None:
        self.conn = conn
        self.offers = offers
        self.requirements = requirements
        self.ai = ai

    def analyze(self, offer_id: str) -> AnalysisResult:
        """Sustituye los requisitos automáticos y conserva los manuales.

        La IA (si está activada) se llama ANTES de abrir la transacción: puede tardar segundos
        y no debe retener el bloqueo de escritura de SQLite. Si falla, se usan las reglas.
        """
        offer = self.offers.get(offer_id)
        if offer is None:
            raise offer_not_found()
        found, source = self._find(offer.title, offer.description)
        with transaction(self.conn):
            if self.offers.get(offer_id) is None:
                raise offer_not_found()
            manual = {
                r.name for r in self.requirements.list_by_offer(offer_id) if r.source == "manual"
            }
            self.requirements.delete_automatic(offer_id)
            for requirement in found:
                if requirement.name not in manual:
                    self.requirements.insert(
                        RequirementRecord(
                            str(uuid.uuid4()), offer_id, requirement.name, requirement.kind, source
                        )
                    )
        return AnalysisResult(source, self.requirements.list_by_offer(offer_id))

    def _find(
        self, title: str, description: str
    ) -> tuple[list[Requirement], Literal["rules", "ai"]]:
        if self.ai is not None and description.strip():
            try:
                found = self.ai.extract_requirements(title, description)
            except AiUnavailable as exc:
                # El mensaje solo lleva el tipo de error o el motivo de parada: seguro en el log.
                logger.warning("Análisis con reglas: %s", exc)
            else:
                if found:
                    return found, "ai"
                logger.warning("Análisis con reglas: la IA no devolvió requisitos")
        # Respaldo: las reglas siempre funcionan y no cuestan nada.
        return extract_requirements(description), "rules"

    def add_manual(self, offer_id: str, name: str, kind: RequirementKind) -> RequirementRecord:
        normalized = normalize_skill(name)
        with transaction(self.conn):
            if self.offers.get(offer_id) is None:
                raise offer_not_found()
            existing = {r.name: r for r in self.requirements.list_by_offer(offer_id)}
            current = existing.get(normalized)
            if current is not None and current.source == "manual":
                raise BusinessRuleError(
                    "REQUIREMENT_ALREADY_EXISTS", f"La oferta ya tiene '{normalized}'"
                )
            if current is not None:
                # Corregir uno automático lo convierte en manual: sobrevive a otro análisis.
                record = replace(current, kind=kind, source="manual")
                self.requirements.update(record)
            else:
                record = RequirementRecord(str(uuid.uuid4()), offer_id, normalized, kind, "manual")
                self.requirements.insert(record)
        return record

    def remove(self, offer_id: str, requirement_id: str) -> None:
        with transaction(self.conn):
            record = self.requirements.get(requirement_id)
            if record is None or record.offer_id != offer_id:
                raise NotFoundError("REQUIREMENT_NOT_FOUND", "El requisito no existe")
            self.requirements.delete(requirement_id)
