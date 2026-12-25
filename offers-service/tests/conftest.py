import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.clients.ai import AiUnavailable, GeneratedQuestion
from app.clients.reminders import RemindersUnavailable
from app.config import Settings
from app.core.reminders import ReminderType
from app.core.types import Requirement
from app.db.connection import connect
from app.db.migrations import migrate
from app.main import create_app

TEST_INTERNAL_KEY = "test-internal-key-0123456789-abcdefghijk"


@dataclass
class FakeRemindersClient:
    """Sustituye a reminders-service en los tests: guarda las llamadas y puede simular una caída."""

    fail: bool = False
    calls: list[tuple[str, ...]] = field(default_factory=list)
    attempts: int = 0

    def put_reminder(
        self, application_id: str, type: ReminderType, title: str, due_at: datetime
    ) -> None:
        self.attempts += 1
        if self.fail:
            raise RemindersUnavailable("simulado")
        self.calls.append(("put", application_id, type, title, due_at.isoformat()))

    def delete_reminders(self, application_id: str) -> None:
        self.attempts += 1
        if self.fail:
            raise RemindersUnavailable("simulado")
        self.calls.append(("delete", application_id))

    def delete_reminder(self, application_id: str, type: ReminderType) -> None:
        self.attempts += 1
        if self.fail:
            raise RemindersUnavailable("simulado")
        self.calls.append(("delete_type", application_id, type))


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
    questions_reply: list[GeneratedQuestion] = field(
        default_factory=lambda: [GeneratedQuestion("¿Qué es una goroutine?", "Concurrencia ligera")]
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
        self.calls += 1
        self._probe_write_lock()
        if self.fail:
            raise AiUnavailable("simulado")
        return self.questions_reply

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


def make_settings(db_path: Path) -> Settings:
    return Settings(db_path=db_path, internal_api_key=TEST_INTERNAL_KEY)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path / "test.sqlite")


@pytest.fixture
def fake_reminders() -> FakeRemindersClient:
    return FakeRemindersClient()


@pytest.fixture
def client(settings: Settings, fake_reminders: FakeRemindersClient) -> Iterator[TestClient]:
    app = create_app(settings, reminders=fake_reminders)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def migrated_conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(tmp_path / "migrated.sqlite")
    migrate(conn)
    yield conn
    conn.close()


@pytest.fixture
def offer_id(client: TestClient) -> str:
    r = client.post(
        "/api/offers", json={"title": "Junior", "description": "Python y SQL. Se valora React."}
    )
    offer: str = r.json()["data"]["id"]
    return offer
