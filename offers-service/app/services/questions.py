"""Caso de uso: generar preguntas de entrevista para una oferta con la IA.

No hay respaldo por reglas: sin IA (desactivada por la regla de coste 0) o si falla, se responde
503 y se conservan las preguntas anteriores.
"""

import sqlite3
import uuid

from app.clients.ai import AiClient, AiUnavailable, clean_questions
from app.db.connection import transaction
from app.repositories.offers import OfferRepository
from app.repositories.questions import QuestionRepository
from app.repositories.records import QuestionRecord
from app.services.errors import ServiceUnavailableError
from app.services.offers import offer_not_found

AI_OFF = "La generación de preguntas necesita la IA, que no está activada"
AI_FAILED = "No se pudieron generar las preguntas. Inténtalo más tarde"


class QuestionService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        offers: OfferRepository,
        questions: QuestionRepository,
        ai: AiClient | None,
    ) -> None:
        self.conn = conn
        self.offers = offers
        self.questions = questions
        self.ai = ai

    def generate(self, offer_id: str) -> list[QuestionRecord]:
        offer = self.offers.get(offer_id)
        if offer is None:
            raise offer_not_found()
        if self.ai is None:
            raise ServiceUnavailableError("AI_UNAVAILABLE", AI_OFF)
        # La IA, fuera de la transacción: puede tardar y no debe bloquear la base de datos.
        try:
            generated = clean_questions(self.ai.generate_questions(offer.title, offer.description))
        except AiUnavailable:
            raise ServiceUnavailableError("AI_UNAVAILABLE", AI_FAILED) from None
        if not generated:
            raise ServiceUnavailableError("AI_UNAVAILABLE", AI_FAILED)
        records = [
            QuestionRecord(str(uuid.uuid4()), offer_id, q.question, q.hint or None)
            for q in generated
        ]
        with transaction(self.conn):
            if self.offers.get(offer_id) is None:
                raise offer_not_found()
            self.questions.replace_for_offer(offer_id, records)
        return records
