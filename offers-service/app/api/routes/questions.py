import sqlite3
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import get_ai, get_conn
from app.api.errors import ok
from app.api.schemas import QuestionOut, QuestionsOut
from app.clients.ai import AiClient
from app.repositories.offers import SqliteOfferRepository
from app.repositories.questions import SqliteQuestionRepository
from app.services.questions import QuestionService

router = APIRouter(prefix="/api/offers/{offer_id}", tags=["questions"])


def get_service(
    conn: Annotated[sqlite3.Connection, Depends(get_conn)],
    ai: Annotated[AiClient | None, Depends(get_ai)],
) -> QuestionService:
    return QuestionService(conn, SqliteOfferRepository(conn), SqliteQuestionRepository(conn), ai)


@router.post("/questions")
def generate_questions(
    offer_id: UUID, service: Annotated[QuestionService, Depends(get_service)]
) -> dict[str, object]:
    """Genera (o vuelve a generar) preguntas de entrevista con la IA."""
    records = service.generate(str(offer_id))
    return ok(QuestionsOut(questions=[QuestionOut.from_record(r) for r in records]))
