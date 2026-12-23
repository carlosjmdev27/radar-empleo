import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.clients.ai import AiUnavailable, AnthropicAiClient, GeneratedQuestion
from app.config import Settings
from app.core.types import Requirement
from app.main import create_app
from tests.conftest import FakeRemindersClient

DESCRIPTION = "Requisitos:\n- Python\nSe valora:\n- React"


@dataclass
class FakeAiClient:
    """IA simulada: nunca llama a la API real (regla de coste 0)."""

    db_path: str = ""
    fail: bool = False
    reply: list[Requirement] = field(
        default_factory=lambda: [
            Requirement("go", "required"),
            Requirement("kubernetes", "desirable"),
        ]
    )
    calls: int = 0
    could_write: list[bool] = field(default_factory=list)

    def extract_requirements(self, title: str, description: str) -> list[Requirement]:
        self.calls += 1
        self._probe_write_lock()
        if self.fail:
            raise AiUnavailable("simulado")
        return self.reply

    def generate_questions(self, title: str, description: str) -> list[GeneratedQuestion]:
        return []

    def _probe_write_lock(self) -> None:
        if not self.db_path:
            return
        other = sqlite3.connect(self.db_path, timeout=0)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.rollback()
            self.could_write.append(True)
        except sqlite3.OperationalError:
            self.could_write.append(False)
        finally:
            other.close()


@pytest.fixture
def fake_ai(settings: Settings) -> FakeAiClient:
    return FakeAiClient(db_path=str(settings.db_path))


@pytest.fixture
def ai_client(settings: Settings, fake_ai: FakeAiClient) -> Iterator[TestClient]:
    app = create_app(settings, reminders=FakeRemindersClient(), ai=fake_ai)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _offer(client: TestClient, description: str = DESCRIPTION) -> str:
    r = client.post("/api/offers", json={"title": "Backend", "description": description})
    offer_id: str = r.json()["data"]["id"]
    return offer_id


def _analyze(client: TestClient, offer_id: str) -> dict[str, Any]:
    r = client.post(f"/api/offers/{offer_id}/analysis")
    assert r.status_code == 200, r.text
    data: dict[str, Any] = r.json()["data"]
    return data


def test_with_ai_the_source_is_ai(ai_client: TestClient) -> None:
    data = _analyze(ai_client, _offer(ai_client))
    assert data["source"] == "ai"
    assert data["requirements"] == [
        {"id": data["requirements"][0]["id"], "name": "go", "kind": "required", "source": "ai"},
        {
            "id": data["requirements"][1]["id"],
            "name": "kubernetes",
            "kind": "desirable",
            "source": "ai",
        },
    ]


def test_ai_failure_falls_back_to_rules(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    fake_ai.fail = True
    data = _analyze(ai_client, _offer(ai_client))
    assert data["source"] == "rules"
    names = {r["name"] for r in data["requirements"]}
    assert names == {"python", "react"}


def test_without_ai_uses_rules(client: TestClient) -> None:
    data = _analyze(client, _offer(client))
    assert data["source"] == "rules"


def test_reanalyzing_with_ai_keeps_manual_requirements(ai_client: TestClient) -> None:
    offer_id = _offer(ai_client)
    ai_client.post(f"/api/offers/{offer_id}/requirements", json={"name": "Go", "kind": "desirable"})
    _analyze(ai_client, offer_id)
    data = _analyze(ai_client, offer_id)
    by_name = {r["name"]: r for r in data["requirements"]}
    assert by_name["go"]["source"] == "manual"
    assert by_name["go"]["kind"] == "desirable"
    assert by_name["kubernetes"]["source"] == "ai"


def test_ai_is_called_outside_any_transaction(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    _analyze(ai_client, _offer(ai_client))
    assert fake_ai.could_write == [True]


def test_unknown_offer_is_404_without_calling_ai(
    ai_client: TestClient, fake_ai: FakeAiClient
) -> None:
    r = ai_client.post("/api/offers/33333333-3333-4333-8333-333333333333/analysis")
    assert r.status_code == 404
    assert fake_ai.calls == 0


def test_empty_description_does_not_call_ai(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    offer_id = ai_client.post("/api/offers", json={"title": "Backend"}).json()["data"]["id"]
    assert _analyze(ai_client, offer_id)["source"] == "rules"
    assert fake_ai.calls == 0


def test_ai_is_off_by_default(settings: Settings) -> None:
    assert settings.ai_enabled is False
    assert create_app(settings, reminders=FakeRemindersClient()).state.ai is None


def test_empty_ai_reply_falls_back_to_rules(ai_client: TestClient, fake_ai: FakeAiClient) -> None:
    fake_ai.reply = []
    data = _analyze(ai_client, _offer(ai_client))
    assert data["source"] == "rules"
    assert {r["name"] for r in data["requirements"]} == {"python", "react"}


def test_ai_enabled_builds_the_client_with_timeout_and_one_retry(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    built: list[dict[str, Any]] = []

    class FakeAnthropic:
        def __init__(self, **kwargs: Any) -> None:
            built.append(kwargs)

    monkeypatch.setattr("app.main.anthropic.Anthropic", FakeAnthropic)
    enabled = settings.model_copy(update={"ai_enabled": True})
    app = create_app(enabled, reminders=FakeRemindersClient())
    assert isinstance(app.state.ai, AnthropicAiClient)
    assert app.state.ai.model == "claude-opus-5-6"
    assert built == [{"timeout": 60, "max_retries": 1}]
