import sqlite3
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.clients.ai import GeneratedQuestion
from app.config import Settings
from app.main import create_app
from tests.conftest import FakeAiClient, FakeRemindersClient

UNKNOWN = "33333333-3333-4333-8333-333333333333"


@pytest.fixture
def fake_ai(settings: Settings) -> FakeAiClient:
    return FakeAiClient(db_path=str(settings.db_path))


@pytest.fixture
def ai_client(settings: Settings, fake_ai: FakeAiClient) -> Iterator[TestClient]:
    app = create_app(settings, reminders=FakeRemindersClient(), ai=fake_ai)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _offer(client: TestClient) -> str:
    r = client.post("/api/offers", json={"title": "Backend Go", "description": "Go y Kubernetes"})
    offer_id: str = r.json()["data"]["id"]
    return offer_id


def test_without_ai_is_503(client: TestClient) -> None:
    r = client.post(f"/api/offers/{_offer(client)}/questions")
    assert r.status_code == 503
    assert r.json()["error"] == {
        "code": "AI_UNAVAILABLE",
        "message": "La generación de preguntas necesita la IA, que no está activada",
    }


def test_ai_failure_is_503_and_keeps_previous_questions(
    ai_client: TestClient, fake_ai: FakeAiClient
) -> None:
    offer_id = _offer(ai_client)
    ai_client.post(f"/api/offers/{offer_id}/questions")
    fake_ai.fail = True
    r = ai_client.post(f"/api/offers/{offer_id}/questions")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert (
        r.json()["error"]["message"] == "No se pudieron generar las preguntas. Inténtalo más tarde"
    )
    detail = ai_client.get(f"/api/offers/{offer_id}").json()["data"]
    assert len(detail["questions"]) == 1


def test_success_saves_and_shows_in_detail(ai_client: TestClient) -> None:
    offer_id = _offer(ai_client)
    r = ai_client.post(f"/api/offers/{offer_id}/questions")
    assert r.status_code == 200
    questions = r.json()["data"]["questions"]
    assert [(q["question"], q["hint"]) for q in questions] == [
        ("¿Qué es una goroutine?", "Concurrencia ligera")
    ]
    detail = ai_client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["questions"] == questions


def test_detail_without_questions_has_empty_list(client: TestClient) -> None:
    assert client.get(f"/api/offers/{_offer(client)}").json()["data"]["questions"] == []


def test_regenerating_replaces(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    offer_id = _offer(ai_client)
    ai_client.post(f"/api/offers/{offer_id}/questions")
    fake_ai.questions_reply = [GeneratedQuestion("Nueva 1", ""), GeneratedQuestion("Nueva 2", "p")]
    ai_client.post(f"/api/offers/{offer_id}/questions")
    detail = ai_client.get(f"/api/offers/{offer_id}").json()["data"]
    assert [(q["question"], q["hint"]) for q in detail["questions"]] == [
        ("Nueva 1", None),
        ("Nueva 2", "p"),
    ]


def test_odd_ai_reply_is_filtered(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    fake_ai.questions_reply = [
        GeneratedQuestion("   ", "vacía"),
        GeneratedQuestion("q" * 600, "h" * 1200),
    ] + [GeneratedQuestion(f"Pregunta {i}", "") for i in range(15)]
    questions = ai_client.post(f"/api/offers/{_offer(ai_client)}/questions").json()["data"][
        "questions"
    ]
    assert len(questions) == 10
    assert len(questions[0]["question"]) == 500
    assert len(questions[0]["hint"]) == 1000


def test_empty_ai_reply_is_503_and_keeps_previous(
    ai_client: TestClient, fake_ai: FakeAiClient
) -> None:
    offer_id = _offer(ai_client)
    ai_client.post(f"/api/offers/{offer_id}/questions")
    fake_ai.questions_reply = [GeneratedQuestion("  ", "")]
    assert ai_client.post(f"/api/offers/{offer_id}/questions").status_code == 503
    assert len(ai_client.get(f"/api/offers/{offer_id}").json()["data"]["questions"]) == 1


def test_unknown_offer_is_404_without_calling_ai(
    ai_client: TestClient, fake_ai: FakeAiClient
) -> None:
    assert ai_client.post(f"/api/offers/{UNKNOWN}/questions").status_code == 404
    assert fake_ai.calls == 0


def test_ai_is_called_outside_any_transaction(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    ai_client.post(f"/api/offers/{_offer(ai_client)}/questions")
    assert fake_ai.could_write == [True]


def test_deleting_the_offer_deletes_its_questions(
    ai_client: TestClient, settings: Settings
) -> None:
    offer_id = _offer(ai_client)
    assert ai_client.post(f"/api/offers/{offer_id}/questions").status_code == 200
    assert ai_client.delete(f"/api/offers/{offer_id}").status_code == 204
    conn = sqlite3.connect(settings.db_path)
    count = conn.execute(
        "SELECT count(*) FROM questions WHERE offer_id = ?", (offer_id,)
    ).fetchone()
    conn.close()
    assert count == (0,)


def test_failure_halfway_through_replacing_keeps_previous_questions(
    ai_client: TestClient, fake_ai: FakeAiClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer_id = _offer(ai_client)
    ai_client.post(f"/api/offers/{offer_id}/questions")
    # Dos preguntas con el mismo id: el DELETE se hace y el segundo INSERT falla de verdad.
    fake_ai.questions_reply = [GeneratedQuestion("Nueva A", ""), GeneratedQuestion("Nueva B", "")]
    repeated = uuid.UUID("44444444-4444-4444-8444-444444444444")
    monkeypatch.setattr("app.services.questions.uuid.uuid4", lambda: repeated)
    r = ai_client.post(f"/api/offers/{offer_id}/questions")
    assert r.status_code == 500
    monkeypatch.undo()
    detail = ai_client.get(f"/api/offers/{offer_id}").json()["data"]
    assert [q["question"] for q in detail["questions"]] == ["¿Qué es una goroutine?"]


class DeletesOfferWhileAnswering(FakeAiClient):
    def generate_questions(self, title: str, description: str) -> list[GeneratedQuestion]:
        conn = sqlite3.connect(self.db_path)
        with conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("DELETE FROM offers")
        conn.close()
        return super().generate_questions(title, description)


def test_offer_deleted_while_ai_answers_is_404(settings: Settings) -> None:
    ai = DeletesOfferWhileAnswering(db_path=str(settings.db_path))
    app = create_app(settings, reminders=FakeRemindersClient(), ai=ai)
    with TestClient(app, raise_server_exceptions=False) as client:
        r = client.post(f"/api/offers/{_offer(client)}/questions")
    assert r.status_code == 404
